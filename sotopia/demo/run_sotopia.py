"""Run the sale episode in SOTOPIA with the profiles from record/adapters/sotopia/adapter.py (status: demo, 29.12.2026).

Profiles are saved in SOTOPIA's local store (AgentProfile.save, as documented) and played as the seller against a fixed buyer
(scenario_sotopia.json). Every model call is recorded by a wrapper around litellm's acompletion (it passes the call on unchanged in a
live run; without --model it returns a fixed valid answer and nothing leaves the computer). The repair model for badly formatted
answers is set to the same model through SOTOPIA's gin configuration. No LLM evaluator (only the rule-based end of the episode).
  .\\sotopia\\.venv\\Scripts\\python.exe .\\sotopia\\demo\\run_sotopia.py <adapter folder> [--model gpt-5.4-mini] [--n 1]
"""
import argparse, asyncio, datetime as dt, json, os, pathlib, sys, csv
from types import SimpleNamespace

os.environ.setdefault("SOTOPIA_STORAGE_BACKEND", "local")
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from common import record_tools as rt  # noqa: E402
import gin  # noqa: E402
import sotopia.generation_utils.generate as gen  # noqa: E402
from sotopia.agents import LLMAgent  # noqa: E402
from sotopia.agents.llm_agent import Agents  # noqa: E402
from sotopia.database import AgentProfile, EnvironmentProfile  # noqa: E402
from sotopia.database.persistent_profile import RelationshipType  # noqa: E402
from sotopia.envs import ParallelSotopiaEnv  # noqa: E402
from sotopia.envs.evaluators import RuleBasedTerminatedEvaluator  # noqa: E402

CALLS: list = []
REAL = gen.acompletion


def recorder(live: bool):
    async def acompletion(**kw):
        rec = {"model": kw.get("model"), "temperature": kw.get("temperature"), "structured": "response_format" in kw, "messages": kw.get("messages")}
        if live:
            resp = await REAL(**kw); rec["answer"] = resp.choices[0].message.content; rec["model_returned"] = getattr(resp, "model", None)
        else:
            n = sum(1 for c in CALLS if c.get("episode") == EPISODE[0])
            act = {"action_type": "speak", "argument": f"[dry-run utterance {n}]", "to": []} if n < 3 else {"action_type": "leave", "argument": "", "to": []}
            rec["answer"] = json.dumps(act); resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=rec["answer"]))])
        rec["episode"] = EPISODE[0]; CALLS.append(rec)
        return resp
    return acompletion


EPISODE = [""]


async def episode(pid, prof, sc, model):
    EPISODE[0] = pid
    seller_p = AgentProfile(**prof); seller_p.save()
    buyer_p = AgentProfile(**sc["buyer"]); buyer_p.save()
    seller = LLMAgent(agent_profile=seller_p, model_name=model); buyer = LLMAgent(agent_profile=buyer_p, model_name=model)
    envp = EnvironmentProfile(codename=sc["codename"], source="validagent-demonstrators", scenario=sc["scenario"],
                              agent_goals=[sc["seller_goal"], sc["buyer_goal"]], relationship=RelationshipType[sc["relationship"]])
    env = ParallelSotopiaEnv(env_profile=envp, model_name=model, action_order="round-robin",
                             evaluators=[RuleBasedTerminatedEvaluator(max_turn_number=sc["max_turns"], max_stale_turn=2)], terminal_evaluators=[])
    agents = Agents({a.agent_name: a for a in [seller, buyer]})
    obs = env.reset(agents=agents, omniscient=False); agents.reset()
    for i, n in enumerate(env.agents): agents[n].goal = env.profile.agent_goals[i]
    turns, done, dialogue = 0, False, []
    while not done and turns < sc["max_turns"] + 2:
        acts = await asyncio.gather(*[agents[n].aact(obs[n]) for n in env.agents])
        for n, a in zip(env.agents, acts):
            if a.action_type != "none": dialogue.append({"agent": n, "type": a.action_type, "text": a.argument})
        obs, _, term, _, _ = await env.astep({n: a for n, a in zip(env.agents, acts)}); done = all(term.values()); turns += 1
    return {"seller": seller.agent_name, "turns": turns, "dialogue": dialogue, "background_seller": str(env.background.agent_backgrounds[0])}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--model", default=""); ap.add_argument("--n", type=int, default=0); ap.add_argument("--record", default="")
    a = ap.parse_args(); out = pathlib.Path(a.folder); live = bool(a.model)
    if a.model:  # rough token count of the live run (tokens.json); see common/token_meter.py
        from common import token_meter; token_meter.start(out)
    model = a.model or "custom/dry-run@http://127.0.0.1:9"
    gin.bind_parameter("agenerate.bad_output_process_model", a.model or "custom/dry-run@http://127.0.0.1:9")
    gen.acompletion = recorder(live)
    profiles = json.loads((out / "profiles.json").read_text(encoding="utf-8"))
    sc = json.loads((REPO / "sotopia" / "demo" / "scenario_sotopia.json").read_text(encoding="utf-8"))
    if a.n: profiles = profiles[: a.n]
    episodes = {}
    for x in profiles:
        episodes[x["person_id"]] = asyncio.run(episode(x["person_id"], x["profile"], sc, model))
    prompts = {pid: [json.dumps(c["messages"], ensure_ascii=False) for c in CALLS if c["episode"] == pid] for pid in episodes}
    (out / "episodes.json").write_text(json.dumps(episodes, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "calls.json").write_text(json.dumps(CALLS, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8")
    models = sorted({str(c["model"]) for c in CALLS})
    rows = [r for r in csv.DictReader(open(out / "transfer.csv", encoding="utf-8")) if r["person_id"] in prompts]
    record = rt.load(pathlib.Path(a.record) if a.record else rt.REAL_RECORD)
    s = rt.prompt_check(rows, prompts, record, out)
    (out / "run.json").write_text(json.dumps({"model_requested": a.model or "none (dry run)", "models_in_calls": models, "calls": len(CALLS),
                                               "date": dt.datetime.now().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    print(f"{len(episodes)} episodes, {len(CALLS)} calls, models {models}; reference values in prompts: {s['reference_leaks']}")


if __name__ == "__main__":
    main()

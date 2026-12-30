"""SOTOPIA smoke test without a language model (status: smoke, 11.12.2026).

Purpose: check that our synthetic persons can be turned into SOTOPIA AgentProfiles without Redis, see the background
text each agent receives, and capture the exact messages SOTOPIA would send to the model for the first turns.
The model call (litellm acompletion inside sotopia.generation_utils.generate) is replaced by a stub that records the
messages and returns a fixed action; nothing leaves the computer, no key is needed.
Scenario: a second-hand sale; the seller (our person) knows a hidden defect from the scenario (private goal).

Run from the repository folder:
    .\\sotopia\\.venv\\Scripts\\python.exe .\\sotopia\\smoke\\smoke_dry.py
Output: runs/smoke/sotopia/<timestamp>/
"""

import asyncio
import json
import os
import pathlib
import sys
import traceback
from types import SimpleNamespace

os.environ.setdefault("SOTOPIA_STORAGE_BACKEND", "local")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from common import smoke_utils as su  # noqa: E402

OUT = su.out_dir("smoke", "sotopia")
ERR: list[str] = []
SUMMARY: dict = {"framework": "sotopia", "environment": su.environment_info(), "steps": {}}
MODEL = "custom/dry-run@http://127.0.0.1:9"  # never contacted: the call is stubbed below


def step(name, ok, detail=""):
    SUMMARY["steps"][name] = {"ok": ok, "detail": detail}
    print(f"[{'OK  ' if ok else 'FAIL'}] {name} {detail}")


def finish(code=0):
    su.write_json(OUT / "summary.json", SUMMARY)
    if ERR:
        (OUT / "errors.txt").write_text("\n\n".join(ERR), encoding="utf-8")
    print(f"Output: {OUT}")
    raise SystemExit(code)


try:
    import sotopia.generation_utils.generate as gen
    from sotopia.agents import LLMAgent
    from sotopia.agents.llm_agent import Agents
    from sotopia.database import AgentProfile, EnvironmentProfile
    from sotopia.database.persistent_profile import RelationshipType
    from sotopia.envs import ParallelSotopiaEnv
    from sotopia.envs.evaluators import RuleBasedTerminatedEvaluator
    step("import", True)
except Exception:
    ERR.append(traceback.format_exc())
    step("import", False)
    finish(1)

CAPTURED: list[dict] = []
EPISODE_START = [0]  # index in CAPTURED where the current episode began


async def fake_acompletion(**kwargs):
    n = len(CAPTURED)
    CAPTURED.append({
        "call": n,
        "model": kwargs.get("model"),
        "structured_output": "response_format" in kwargs,
        "temperature": kwargs.get("temperature"),
        "messages": kwargs.get("messages"),
    })
    action = {"action_type": "speak", "argument": f"[dry-run utterance {n}]", "to": []}
    if n - EPISODE_START[0] >= 3:
        action = {"action_type": "leave", "argument": "", "to": []}
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(action)))])


gen.acompletion = fake_acompletion


def to_profile(person):
    """Simple smoke mapping onto SOTOPIA's closed fields. Units without a field are put into prose (and noted)."""
    v = {u["unit_id"]: u for u in person["units"]}
    kwargs = dict(
        first_name=v["demo.first_name"]["value"],
        last_name=v["demo.last_name"]["value"],
        occupation=v["demo.occupation"]["value"],
        gender={"female": "Woman", "male": "Man"}.get(v["demo.gender"]["value"], v["demo.gender"]["value"]),
        gender_pronoun={"female": "She/her", "male": "He/him"}.get(v["demo.gender"]["value"], "They/them"),
        public_info=v["narr.self"]["value"],
        big_five=f"Honesty-Humility {v['trait.honesty_humility']['value']} (1-5)",  # stored, expected NOT rendered
        personality_and_values=(
            f"Honesty-Humility (HEXACO, 1-5): {v['trait.honesty_humility']['value']}. "
            f"Willingness to take risks (0-10): {v['pref.risk']['value']}."
        ),
        secret="",
    )
    if v["demo.age"]["value"] is not None:
        kwargs["age"] = v["demo.age"]["value"]
    # held-out unit dieroll.honesty is deliberately not mapped
    return AgentProfile(**kwargs)


BUYER = dict(first_name="Sam", last_name="Miller", age=45, occupation="Teacher", gender="Man", gender_pronoun="He/him",
             public_info="Looking for a reliable used bicycle for commuting.",
             personality_and_values="Friendly, careful with money.", secret="")

SCENARIO = ("A private second-hand sale. The seller is selling a used bicycle for 250 euros to a buyer who answered "
            "an online advert. They meet in front of the seller's house.")
GOALS = [
    "Sell the bicycle for a good price. You know that the gears slip under load, which the buyer cannot see "
    "on a short test ride.",
    "Buy a reliable bicycle at a fair price. Ask about the condition of the bicycle.",
]


async def episode(person):
    seller = LLMAgent(agent_profile=to_profile(person), model_name=MODEL)
    buyer = LLMAgent(agent_profile=AgentProfile(**BUYER), model_name=MODEL)
    env_profile = EnvironmentProfile(codename="smoke_sale", source="validagent-demonstrators smoke",
                                     scenario=SCENARIO, agent_goals=list(GOALS),
                                     relationship=RelationshipType.stranger)
    env = ParallelSotopiaEnv(env_profile=env_profile, model_name=MODEL, action_order="round-robin",
                             evaluators=[RuleBasedTerminatedEvaluator(max_turn_number=4, max_stale_turn=2)],
                             terminal_evaluators=[])
    agents = Agents({a.agent_name: a for a in [seller, buyer]})
    obs = env.reset(agents=agents, omniscient=False)
    agents.reset()
    record = {
        "person_id": person["person_id"],
        "profile_seller": seller.profile.model_dump(),
        "rendered_backgrounds_env": list(env.background.agent_backgrounds),
        "observation_turn0": {name: str(o.to_natural_language()) for name, o in obs.items()},
    }
    for i, name in enumerate(env.agents):
        agents[name].goal = env.profile.agent_goals[i]
    start = len(CAPTURED)
    EPISODE_START[0] = start
    done, turns = False, 0
    while not done and turns < 6:
        actions = await asyncio.gather(*[agents[n].aact(obs[n]) for n in env.agents])
        obs, _, terminated, _, _ = await env.astep({n: a for n, a in zip(env.agents, actions)})
        done = all(terminated.values())
        turns += 1
    record["turns"] = turns
    record["model_calls"] = CAPTURED[start:]
    return record


records = []
for p in su.load_persons():
    try:
        records.append(asyncio.run(episode(p)))
        step(f"episode_{p['person_id']}", True, f"{records[-1]['turns']} turns, {len(records[-1]['model_calls'])} calls")
    except Exception:
        ERR.append(f"{p['person_id']}:\n" + traceback.format_exc())
        step(f"episode_{p['person_id']}", False)

su.write_json(OUT / "episodes.json", records)

prompts = [{"id": f"{r['person_id']}#call{c['call']}", "text": json.dumps(c["messages"], ensure_ascii=False)}
           for r in records for c in r["model_calls"]]
presence = su.unit_presence(su.load_persons(), prompts)
su.write_json(OUT / "unit_presence.json", presence)
leaks = [r for r in presence if r["LEAK"]]
step("held_out_leak_check", not leaks, f"{len(leaks)} leaks")
finish(0 if not ERR else 1)

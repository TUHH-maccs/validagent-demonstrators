"""Run the village scenario in Concordia with the players from record/adapters/concordia/adapter.py (status: demo, 29.12.2026).

Villages of 5 households (scenario_concordia.json); route a (documented context) or b (verbatim memories). Without --model a recording
version of Concordia's own debug model (NoLanguageModel) is used; with --model gpt-5.4-mini the small class in model_openai.py.
Embedder: a fixed bag-of-words hash (deterministic, no download). Every prompt and the memories after the run are stored; the prompt
check attributes a prompt to a person if it contains the person's name, and says whether a value appeared in prompts of the
initializer (backstory) or in the person's own prompts.
  .\\concordia\\.venv\\Scripts\\python.exe .\\concordia\\demo\\run_concordia.py <adapter folder> --route a|b [--model gpt-5.4-mini] [--n 5]
"""
import argparse, csv, datetime as dt, hashlib, json, pathlib, sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "concordia" / "demo"))
from common import record_tools as rt  # noqa: E402
import numpy as np  # noqa: E402
import concordia.prefabs.entity as entity_prefabs  # noqa: E402
import concordia.prefabs.game_master as gm_prefabs  # noqa: E402
from concordia.components.agent import memory as memory_component  # noqa: E402
from concordia.language_model import no_language_model  # noqa: E402
from concordia.prefabs.simulation import generic as simulation  # noqa: E402
from concordia.typing import prefab as prefab_lib  # noqa: E402
from concordia.utils import helper_functions  # noqa: E402


class RecordingModel(no_language_model.NoLanguageModel):
    """Concordia's debug model, recording every prompt (dry run; nothing leaves the computer)."""
    def __init__(self, rec):
        super().__init__(); self._rec = rec

    def sample_text(self, prompt, **kw):
        ans = "[dry-run text]"
        if "In what action spec format should" in prompt:
            ans = json.dumps({"call_to_action": "What does {name} do next?", "output_type": "free", "options": [], "tag": None})
        self._rec.append({"call": len(self._rec), "type": "text", "prompt": prompt, "answer": ans}); return ans

    def sample_choice(self, prompt, responses, **kw):
        self._rec.append({"call": len(self._rec), "type": "choice", "prompt": prompt, "answer": responses[0]}); return 0, responses[0], {}


def embedder(text: str) -> np.ndarray:
    v = np.zeros(64)
    for w in text.lower().split():
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
    n = np.linalg.norm(v); return v / n if n else v


def config(players, route, sc):
    prefabs = {**helper_functions.get_package_classes(entity_prefabs), **helper_functions.get_package_classes(gm_prefabs)}
    names = [p["name"] for p in players]
    init = {"name": "initial setup rules", "next_game_master_name": "default rules", "shared_memories": [sc["premise"]]}
    if route == "a":
        init["player_specific_context"] = {p["name"]: p["context"] for p in players}
    else:
        init["player_specific_memories"] = {p["name"]: p["memories"] for p in players}
        init["skip_formative_memories_for"] = names
    inst = [prefab_lib.InstanceConfig(prefab="basic__Entity", role=prefab_lib.Role.ENTITY, params={"name": n, "goal": sc["goal"]}) for n in names]
    inst += [prefab_lib.InstanceConfig(prefab="generic__GameMaster", role=prefab_lib.Role.GAME_MASTER,
                                       params={"name": "default rules", "extra_event_resolution_steps": ""}),
             prefab_lib.InstanceConfig(prefab="formative_memories_initializer__GameMaster", role=prefab_lib.Role.INITIALIZER, params=init)]
    return prefab_lib.Config(default_premise=sc["premise"], default_max_steps=sc["max_steps"], prefabs=prefabs, instances=inst)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--route", choices=["a", "b"], required=True)
    ap.add_argument("--model", default=""); ap.add_argument("--n", type=int, default=0); ap.add_argument("--record", default="")
    a = ap.parse_args(); out = pathlib.Path(a.folder); sub = out / f"route_{a.route}"
    if a.model:  # rough token count of the live run (tokens.json); see common/token_meter.py
        from common import token_meter; token_meter.start(sub)
    players = json.loads((out / "players.json").read_text(encoding="utf-8"))
    sc = json.loads((REPO / "concordia" / "demo" / "scenario_concordia.json").read_text(encoding="utf-8"))
    if a.n: players = players[: a.n]
    k = sc["households_per_village"]; villages = [players[i:i + k] for i in range(0, len(players), k)]
    all_calls, memories, prompts, kinds = [], {}, {}, {}
    for vi, vil in enumerate(villages):
        rec = []
        if a.model:
            from model_openai import OpenAIChatModel
            model = OpenAIChatModel(a.model, rec)
        else:
            model = RecordingModel(rec)
        sim = simulation.Simulation(config=config(vil, a.route, sc), model=model, embedder=embedder)
        sim.play(max_steps=sc["max_steps"], raw_log=[])
        for e in sim.get_entities():
            try: memories[e.name] = e.get_component(memory_component.DEFAULT_MEMORY_COMPONENT_KEY).get_raw_memory()["text"].tolist()
            except Exception as ex: memories[e.name] = [f"could not read: {ex}"]
        for c in rec:
            c["village"] = vi; all_calls.append(c)
            for p in vil:
                if p["name"] in c["prompt"]:
                    kind = "initializer" if ("Role Playing Master Class" in c["prompt"] or "protagonist" in c["prompt"]) else (
                        "own" if f"Recent observations of {p['name']}" in c["prompt"] or f"you are {p['name']}".lower() in c["prompt"].lower()
                        or f"What would {p['name']}" in c["prompt"] or f"What does {p['name']}" in c["prompt"] else "game master")
                    prompts.setdefault(p["person_id"], []).append(c["prompt"]); kinds.setdefault(p["person_id"], []).append(kind)
    sub.mkdir(parents=True, exist_ok=True)
    (sub / "calls.json").write_text(json.dumps(all_calls, indent=1, ensure_ascii=False), encoding="utf-8")
    (sub / "memories.json").write_text(json.dumps(memories, indent=1, ensure_ascii=False), encoding="utf-8")
    rows = [r for r in csv.DictReader(open(sub / "transfer.csv", encoding="utf-8")) if r["person_id"] in prompts]
    record = rt.load(pathlib.Path(a.record) if a.record else rt.REAL_RECORD)
    s = rt.prompt_check(rows, prompts, record, sub)
    # where did the values arrive: in prompts of the initializer, in the person's own prompts, in the person's memory
    name_of = {p["person_id"]: p["name"] for p in players}; where = {}
    for r in rows:
        if not r["text_sent"]: continue
        ps, ks = prompts.get(r["person_id"], []), kinds.get(r["person_id"], [])
        w = where.setdefault(r["variable"], {"sent": 0, "in_initializer_prompts": 0, "in_own_prompts": 0, "in_game_master_prompts": 0, "in_memory": 0})
        w["sent"] += 1
        for kind in ("initializer", "own", "game master"):
            if any(r["text_sent"] in t for t, kk in zip(ps, ks) if kk == kind): w[f"in_{kind.replace(' ', '_')}_prompts"] += 1
        if any(r["text_sent"] in mm for mm in memories.get(name_of[r["person_id"]], [])): w["in_memory"] += 1
    (sub / "where.json").write_text(json.dumps(where, indent=1), encoding="utf-8")
    md = ["| variable | sent | in initializer prompts | in own prompts | in game master prompts | in own memory |", "|---|---|---|---|---|---|"]
    md += [f"| {v} | {w['sent']} | {w['in_initializer_prompts']} | {w['in_own_prompts']} | {w['in_game_master_prompts']} | {w['in_memory']} |" for v, w in where.items()]
    (sub / "where.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (sub / "run.json").write_text(json.dumps({"route": a.route, "model": a.model or "none (dry run)", "villages": len(villages), "calls": len(all_calls),
                                              "date": dt.datetime.now().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    print(f"route {a.route}: {len(villages)} villages, {len(all_calls)} calls; reference values in prompts: {s['reference_leaks']}")


if __name__ == "__main__":
    main()

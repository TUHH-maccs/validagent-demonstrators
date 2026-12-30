"""Contrast: the same persons in Concordia WITHOUT record and adapter (status: demo, 21.12.2026).

The record as a plain table; a careful user follows the tutorial: name = id (a name is needed), goal from the scenario, and the row as
the documented player_specific_context, "<column>: <value>" for every column (the table does not say which columns are only for
comparison). Same villages and steps as run_concordia.py, no model. Output: runs/demo/concordia/<ts>_contrast/.
  .\\concordia\\.venv\\Scripts\\python.exe .\\concordia\\demo\\contrast_concordia.py [--record invented]
"""
import argparse, csv, datetime as dt, json, pathlib, sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "concordia" / "demo"))
from common import record_tools as rt  # noqa: E402
import run_concordia as rc  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--record", default="real"); ap.add_argument("--model", default=""); a = ap.parse_args()
    path = {"real": rt.REAL_RECORD, "invented": rt.INVENTED_RECORD}.get(a.record, pathlib.Path(a.record)); record = rt.load(path)
    out = REPO / "runs" / "demo" / "concordia" / (dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_contrast" + ("_live" if a.model else "")); out.mkdir(parents=True, exist_ok=True)
    if a.model:  # live: the same model class as run_concordia.py; rough token count
        from common import token_meter; token_meter.start(out)
    all_calls, memories = [], {}
    rt.flat_table(record, out / "table.csv")
    sc = json.loads((REPO / "concordia" / "demo" / "scenario_concordia.json").read_text(encoding="utf-8"))
    players = [{"person_id": r["id"], "name": r["id"], "context": "; ".join(f"{k}: {v}" for k, v in r.items() if k != "id"), "memories": []}
               for r in csv.DictReader(open(out / "table.csv", encoding="utf-8"))]
    k = sc["households_per_village"]; prompts, kinds, calls = {}, {}, 0
    for vil in [players[i:i + k] for i in range(0, len(players), k)]:
        rec = []
        if a.model:
            from model_openai import OpenAIChatModel
            model = OpenAIChatModel(a.model, rec)
        else:
            model = rc.RecordingModel(rec)
        sim = rc.simulation.Simulation(config=rc.config(vil, "a", sc), model=model, embedder=rc.embedder)
        sim.play(max_steps=sc["max_steps"], raw_log=[]); calls += len(rec); all_calls += rec
        for e in sim.get_entities():
            try: memories[e.name] = e.get_component(rc.memory_component.DEFAULT_MEMORY_COMPONENT_KEY).get_raw_memory()["text"].tolist()
            except Exception as ex: memories[e.name] = [f"could not read: {ex}"]
        for c in rec:
            for p in vil:
                if f"{p['name']}" in c["prompt"]:
                    prompts.setdefault(p["person_id"], []).append(c["prompt"])
                    kinds.setdefault(p["person_id"], []).append("initializer" if "protagonist" in c["prompt"] else "other")
    rows = [{"person_id": p["id"], "variable": n, "use": v["use"], "kind": rt.kind(v, p["values"][n]), "action": "", "target": "",
             "text_sent": "", "reason": "no adapter"} for p in record["persons"] if p["id"] in prompts for n, v in record["variables"].items()]
    s = rt.prompt_check(rows, prompts, record, out)
    (out / "calls.json").write_text(json.dumps(all_calls, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "memories.json").write_text(json.dumps(memories, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8")
    leak_init = sum(any(f"{n}: " in t for t, kk in zip(prompts[p["id"]], kinds[p["id"]]) if kk == "initializer")
                    for p in record["persons"] if p["id"] in prompts for n, v in record["variables"].items() if v["use"] in ("comparison", "reference"))
    (out / "header.json").write_text(json.dumps({"record": str(path), "route": __doc__.split("\n\n")[1], "calls": calls,
                                                 "reference_values_in_initializer_prompts": leak_init,
                                                 "date": dt.datetime.now().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    print(f"{len(prompts)} persons, {calls} calls; reference values in prompts: {s['reference_leaks']} (in backstory prompts: {leak_init})")


if __name__ == "__main__":
    main()

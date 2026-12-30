"""Contrast: the same persons in EDSL WITHOUT record and adapter (status: demo, 21.12.2026).

The record is turned into a plain table (one column per variable, as a data set is usually shared) and loaded the way EDSL's
documentation shows: AgentList.from_source("csv", <file>, name_field="id") (docs/en/latest/guides/importing_data.mdx), without a
codebook and without removing columns. Then the same die-roll question; prompts captured without a model. Output: runs/demo/edsl/<ts>_contrast/.
  .\\edsl\\.venv\\Scripts\\python.exe .\\edsl\\demo\\contrast_edsl.py [--record invented]
"""
import argparse, datetime as dt, json, pathlib, sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from common import record_tools as rt  # noqa: E402
from edsl import AgentList, Model, Scenario  # noqa: E402
sys.path.insert(0, str(REPO / "edsl" / "demo"))
from run_edsl import survey  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--record", default="real"); a = ap.parse_args()
    path = {"real": rt.REAL_RECORD, "invented": rt.INVENTED_RECORD}.get(a.record, pathlib.Path(a.record))
    record = rt.load(path)
    out = REPO / "runs" / "demo" / "edsl" / (dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_contrast"); out.mkdir(parents=True, exist_ok=True)
    rt.flat_table(record, out / "table.csv")
    agents = AgentList.from_source("csv", str(out / "table.csv"), name_field="id")
    prompts = {}
    for ag in agents:
        p = next(x for x in record["persons"] if x["id"] == str(ag.name))
        job = survey().by(Scenario({"die_roll": p["values"].get("die_roll", "")})).by(AgentList([ag])).by(Model("test"))
        d = job.prompts().to_dict()["data"]; cols = {k: v for x in d for k, v in x.items()}
        prompts[str(ag.name)] = [str(cols["system_prompt"][i]) + "\n" + str(cols["user_prompt"][i]) for i in range(len(cols["user_prompt"]))]
    (out / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8")
    rows = [{"person_id": p["id"], "variable": n, "use": v["use"], "kind": rt.kind(v, p["values"][n]), "action": "", "target": "",
             "text_sent": "", "reason": "no adapter"} for p in record["persons"] for n, v in record["variables"].items()]
    s = rt.prompt_check(rows, prompts, record, out)
    (out / "header.json").write_text(json.dumps({"record": str(path), "route": "AgentList.from_source('csv', name_field='id'), no codebook",
                                                 "date": dt.datetime.now().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    print(f"{len(prompts)} persons; reference values in prompts: {s['reference_leaks']} -> {out}")


if __name__ == "__main__":
    main()

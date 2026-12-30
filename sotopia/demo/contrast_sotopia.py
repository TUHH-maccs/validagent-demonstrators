"""Contrast: the same persons in SOTOPIA WITHOUT record and adapter (status: demo, 21.12.2026).

The record as a plain table (as a data set is usually shared). A careful user fills SOTOPIA's AgentProfile from it, using the fields of
the documented profile (docs: python_API/database/persistant_profile; POST /agents):
  first_name = id (a name is required), age = age, gender = gender as in the table, occupation = occupational_status,
  big_five = "honesty_humility: <value>" (SOTOPIA's field for personality traits),
  public_info = every other column as "<column>: <value>" (the table does not say which columns are only for comparison).
Choices are listed in header.json. Same scenario and buyer as run_sotopia.py; no model (recording stand-in). Output: runs/demo/sotopia/<ts>_contrast/.
  .\\sotopia\\.venv\\Scripts\\python.exe .\\sotopia\\demo\\contrast_sotopia.py [--record invented]
"""
import argparse, asyncio, csv, datetime as dt, json, os, pathlib, sys

os.environ.setdefault("SOTOPIA_STORAGE_BACKEND", "local")
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "sotopia" / "demo"))
from common import record_tools as rt  # noqa: E402
import run_sotopia as rs  # noqa: E402
import gin  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--record", default="real"); a = ap.parse_args()
    path = {"real": rt.REAL_RECORD, "invented": rt.INVENTED_RECORD}.get(a.record, pathlib.Path(a.record)); record = rt.load(path)
    out = REPO / "runs" / "demo" / "sotopia" / (dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_contrast"); out.mkdir(parents=True, exist_ok=True)
    rt.flat_table(record, out / "table.csv")
    sc = json.loads((REPO / "sotopia" / "demo" / "scenario_sotopia.json").read_text(encoding="utf-8"))
    gin.bind_parameter("agenerate.bad_output_process_model", "custom/dry-run@http://127.0.0.1:9")
    rs.gen.acompletion = rs.recorder(False)
    direct = {"id", "age", "gender", "occupational_status", "honesty_humility"}
    episodes, errors = {}, {}
    for row in csv.DictReader(open(out / "table.csv", encoding="utf-8")):
        prof = {"first_name": row["id"], "last_name": "", "age": row["age"], "gender": row["gender"], "occupation": row.get("occupational_status", ""),
                "big_five": f"honesty_humility: {row['honesty_humility']}",
                "public_info": "; ".join(f"{k}: {v}" for k, v in row.items() if k not in direct)}
        try:
            episodes[row["id"]] = asyncio.run(rs.episode(row["id"], prof, sc, "custom/dry-run@http://127.0.0.1:9"))
        except Exception as e:  # e.g. an empty age cannot be read as a number
            errors[row["id"]] = f"{type(e).__name__}: {str(e)[:300]}"
    prompts = {pid: [json.dumps(c["messages"], ensure_ascii=False) for c in rs.CALLS if c["episode"] == pid] for pid in episodes}
    (out / "episodes.json").write_text(json.dumps(episodes, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8")
    rows = [{"person_id": p["id"], "variable": n, "use": v["use"], "kind": rt.kind(v, p["values"][n]), "action": "", "target": "",
             "text_sent": "", "reason": "no adapter"} for p in record["persons"] if p["id"] in prompts for n, v in record["variables"].items()]
    s = rt.prompt_check(rows, prompts, record, out)
    (out / "header.json").write_text(json.dumps({"record": str(path), "route": __doc__.split("\n\n")[1], "errors": errors,
                                                 "date": dt.datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(episodes)} episodes, {len(errors)} profiles failed; reference values in prompts: {s['reference_leaks']} -> {out}")


if __name__ == "__main__":
    main()

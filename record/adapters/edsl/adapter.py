"""Adapter record -> EDSL (29.12.2026). Writes agents.json (AgentList), scenarios.json (ScenarioList), report.txt and transfer.csv.
  .\\edsl\\.venv\\Scripts\\python.exe record\\adapters\\edsl\\adapter.py <record.json> <output folder>"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import transfer as tf
from edsl import Agent, AgentList, Scenario, ScenarioList

record, out = tf.load(sys.argv[1]), pathlib.Path(sys.argv[2])
m = tf.load(pathlib.Path(__file__).with_name("mapping.json"))
inputs, rows = tf.apply(record, m, m["transfer"])
agents = AgentList([Agent(name=i["name"], traits=i.get("traits", {}), codebook=i.get("codebook", {})) for i in inputs.values()])
scenarios = ScenarioList([Scenario({"person_id": pid, **i.get("scenario", {})}) for pid, i in inputs.items()])
out.mkdir(parents=True, exist_ok=True)
(out / "agents.json").write_text(json.dumps(agents.to_dict(), indent=1, ensure_ascii=False), encoding="utf-8")
(out / "scenarios.json").write_text(json.dumps(scenarios.to_dict(), indent=1, ensure_ascii=False), encoding="utf-8")
tf.write(out, record, m, m["transfer"], rows)

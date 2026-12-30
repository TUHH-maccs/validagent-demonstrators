"""Adapter record -> SOTOPIA (29.12.2026). Writes profiles.json (one AgentProfile per person), report.txt and transfer.csv.
  .\\sotopia\\.venv\\Scripts\\python.exe record\\adapters\\sotopia\\adapter.py <record.json> <output folder>"""
import json, os, pathlib, sys
os.environ.setdefault("SOTOPIA_STORAGE_BACKEND", "local")  # no Redis needed: SOTOPIA keeps its data in local files
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import transfer as tf
from sotopia.database.persistent_profile import BaseAgentProfile

record, out = tf.load(sys.argv[1]), pathlib.Path(sys.argv[2])
m = tf.load(pathlib.Path(__file__).with_name("mapping.json"))
inputs, rows = tf.apply(record, m, m["transfer"])
profiles = []
for pid, inp in inputs.items():
    prof = {k: "; ".join(v) if isinstance(v, list) else v for k, v in inp.items()}
    BaseAgentProfile(**prof)  # SOTOPIA's own check of the profile
    profiles.append({"person_id": pid, "profile": prof})
out.mkdir(parents=True, exist_ok=True)
(out / "profiles.json").write_text(json.dumps(profiles, indent=1, ensure_ascii=False), encoding="utf-8")
tf.write(out, record, m, m["transfer"], rows)

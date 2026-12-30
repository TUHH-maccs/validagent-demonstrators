"""Adapter record -> Concordia (29.12.2026). Writes players.json (per person name, context for route a, memories for route b)
and route_a/, route_b/ with report.txt and transfer.csv.
  .\\concordia\\.venv\\Scripts\\python.exe record\\adapters\\concordia\\adapter.py <record.json> <output folder>"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import transfer as tf

record, out = tf.load(sys.argv[1]), pathlib.Path(sys.argv[2])
m = tf.load(pathlib.Path(__file__).with_name("mapping.json"))
(a, ra), (b, rb) = [tf.apply(record, m, m["transfer"][k]) for k in ("a", "b")]
players = [{"person_id": pid, "name": a[pid]["name"], "context": "\n".join(a[pid].get("player_specific_context", [])),
            "memories": b[pid].get("player_specific_memories", [])} for pid in a]
out.mkdir(parents=True, exist_ok=True)
(out / "players.json").write_text(json.dumps(players, indent=1, ensure_ascii=False), encoding="utf-8")
for k, rows in (("a", ra), ("b", rb)):
    tf.write(out / f"route_{k}", record, m, m["transfer"][k], rows, title_route=f"; route {k}")

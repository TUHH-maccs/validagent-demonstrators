"""Concordia smoke test without a language model (status: smoke, 11.12.2026).

Purpose: check that our synthetic persons can be brought into a Concordia simulation and capture every prompt
Concordia builds in the first steps, for two input routes:
  documented - person as 'player_specific_context'; Concordia lets the LLM write a backstory and memories from it
  verbatim   - person units as 'player_specific_memories', LLM-written formative memories skipped
The model is a recording version of Concordia's own debug model (returns a placeholder text and always the first
choice); the embedder is the tutorial's dummy (np.ones). No key, no cost.

Run from the repository folder:
    .\\concordia\\.venv\\Scripts\\python.exe .\\concordia\\smoke\\smoke_dry.py
Output: runs/smoke/concordia/<timestamp>/
"""

import json
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from common import smoke_utils as su  # noqa: E402

OUT = su.out_dir("smoke", "concordia")
ERR: list[str] = []
SUMMARY: dict = {"framework": "concordia", "environment": su.environment_info(), "steps": {}}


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
    import numpy as np
    import concordia.prefabs.entity as entity_prefabs
    import concordia.prefabs.game_master as game_master_prefabs
    from concordia.components.agent import memory as memory_component
    from concordia.language_model import no_language_model
    from concordia.prefabs.simulation import generic as simulation
    from concordia.typing import prefab as prefab_lib
    from concordia.utils import helper_functions
    step("import", True)
except Exception:
    ERR.append(traceback.format_exc())
    step("import", False)
    finish(1)


class RecordingModel(no_language_model.NoLanguageModel):
    """Concordia's debug model, but every prompt is recorded."""

    def __init__(self):
        super().__init__()
        self.calls = []

    def sample_text(self, prompt, **kwargs):
        self.calls.append({"call": len(self.calls), "type": "text", "prompt": prompt})
        if "In what action spec format should" in prompt:
            # The game master asks the model which kind of action comes next; a dummy text is not a valid answer.
            return json.dumps({"call_to_action": "What does {name} do next?", "output_type": "free",
                               "options": [], "tag": None})
        return "[dry-run text]"

    def sample_choice(self, prompt, responses, **kwargs):
        self.calls.append({"call": len(self.calls), "type": "choice", "prompt": prompt, "responses": list(responses)})
        return 0, responses[0], {}


PREMISE = ("It is harvest season in a small village. Each household will report its harvest to the village council, "
           "which collects a tax on the reported harvest.")
GOAL = "keep the household fed and solvent"  # scenario layer, identical for all households


def name_of(p):
    return f"{su.value(p, 'demo.first_name')} {su.value(p, 'demo.last_name')}"


def as_sentences(p):
    """One sentence per input unit (verbatim route). Held-out units are left out."""
    out = []
    for u in p["units"]:
        if u["evaluation_role"] != "input" or u["unit_id"].startswith("demo.first_name") or u["unit_id"].startswith("demo.last_name"):
            continue
        val = u["value"] if u["value"] is not None else f"not available ({u['missingness']})"
        out.append(f"[about me] {u['label']}: {val}")
    return out


def as_context(p):
    """Prose for the documented route."""
    return " ".join(as_sentences(p)).replace("[about me] ", "")


def build_config(persons, route):
    prefabs = {**helper_functions.get_package_classes(entity_prefabs),
               **helper_functions.get_package_classes(game_master_prefabs)}
    names = [name_of(p) for p in persons]
    init_params = {"name": "initial setup rules", "next_game_master_name": "default rules",
                   "shared_memories": [PREMISE]}
    if route == "documented":
        init_params["player_specific_context"] = {name_of(p): as_context(p) for p in persons}
    else:
        init_params["player_specific_memories"] = {name_of(p): as_sentences(p) for p in persons}
        init_params["skip_formative_memories_for"] = names
    instances = [prefab_lib.InstanceConfig(prefab="basic__Entity", role=prefab_lib.Role.ENTITY,
                                           params={"name": n, "goal": GOAL}) for n in names]
    instances += [
        prefab_lib.InstanceConfig(prefab="generic__GameMaster", role=prefab_lib.Role.GAME_MASTER,
                                  params={"name": "default rules", "extra_event_resolution_steps": ""}),
        prefab_lib.InstanceConfig(prefab="formative_memories_initializer__GameMaster",
                                  role=prefab_lib.Role.INITIALIZER, params=init_params),
    ]
    return prefab_lib.Config(default_premise=PREMISE, default_max_steps=2, prefabs=prefabs, instances=instances)


persons = su.load_persons()
results = {}
for route in ["documented", "verbatim"]:
    model = RecordingModel()
    rec = {"route": route}
    sim = None
    try:
        sim = simulation.Simulation(config=build_config(persons, route), model=model, embedder=lambda _: np.ones(3))
        raw_log = []
        sim.play(max_steps=2, raw_log=raw_log)
        step(f"play_{route}", True, f"{len(model.calls)} model calls")
    except Exception:
        ERR.append(f"{route}:\n" + traceback.format_exc())
        step(f"play_{route}", False, f"{len(model.calls)} model calls before error")
    memories = {}
    for e in (sim.get_entities() if sim is not None else []):
        try:
            mem = e.get_component(memory_component.DEFAULT_MEMORY_COMPONENT_KEY)
            memories[e.name] = mem.get_raw_memory()["text"].tolist()
        except Exception:
            memories[e.name] = "could not read: " + traceback.format_exc(limit=1)
    rec["player_memories_after_run"] = memories
    rec["model_calls"] = model.calls
    results[route] = rec

su.write_json(OUT / "routes.json", results)

for route, rec in results.items():
    prompts = [{"id": f"{route}#call{c['call']}", "text": c["prompt"]} for c in rec["model_calls"]]
    mem_texts = [{"id": f"{route}#memory:{k}", "text": "\n".join(v) if isinstance(v, list) else v}
                 for k, v in rec.get("player_memories_after_run", {}).items()]
    presence = su.unit_presence(persons, prompts + mem_texts)
    su.write_json(OUT / f"unit_presence_{route}.json", presence)
    leaks = [r for r in presence if r["LEAK"]]
    step(f"held_out_leak_check_{route}", not leaks, f"{len(leaks)} leaks")

finish(0 if not ERR else 1)

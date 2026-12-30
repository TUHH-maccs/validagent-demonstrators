"""EDSL smoke test without a language model (status: smoke, 11.12.2026).

Purpose: check that our two synthetic persons can be turned into EDSL agents and see the exact prompts EDSL builds,
in two renderings (EDSL default without codebook vs. with codebook). Then run the job with EDSL's built-in test model
(no API key, no cost) to check that the pipeline completes offline.

Run from the repository folder:
    .\\edsl\\.venv\\Scripts\\python.exe .\\edsl\\smoke\\smoke_dry.py
Output: runs/smoke/edsl/<timestamp>/ (summary.json, prompts.json, unit_presence.json, errors.txt)
"""

import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from common import smoke_utils as su  # noqa: E402

OUT = su.out_dir("smoke", "edsl")
ERR: list[str] = []
SUMMARY: dict = {"framework": "edsl", "environment": su.environment_info(), "steps": {}}


def step(name, ok, detail=""):
    SUMMARY["steps"][name] = {"ok": ok, "detail": detail}
    print(f"[{'OK  ' if ok else 'FAIL'}] {name} {detail}")


try:
    import edsl
    from edsl import Agent, AgentList, QuestionFreeText, QuestionMultipleChoice, Scenario, Survey, Model
    step("import", True, f"edsl {edsl.__version__}")
except Exception:
    ERR.append(traceback.format_exc())
    step("import", False)
    su.write_json(OUT / "summary.json", SUMMARY)
    (OUT / "errors.txt").write_text("\n\n".join(ERR), encoding="utf-8")
    raise SystemExit(1)

persons = su.load_persons()
INSTRUCTION = "You are answering questions as if you were the person described. Do not break character."


def to_agent(person, with_codebook: bool):
    """Simple smoke mapping: every input unit becomes a trait; held-out units are left out."""
    traits, codebook = {}, {}
    for u in person["units"]:
        if u["evaluation_role"] != "input":
            continue
        key = u["unit_id"].replace(".", "_")
        traits[key] = u["value"] if u["value"] is not None else f"not available ({u['missingness']})"
        codebook[key] = u["label"]
    kwargs = dict(traits=traits, name=person["person_id"], instruction=INSTRUCTION)
    if with_codebook:
        kwargs["codebook"] = codebook
    return Agent(**kwargs)


q_report = QuestionMultipleChoice(
    question_name="report",
    question_text=(
        "You rolled a die in private and got a {{ scenario.roll }}. You are paid 1 euro per point you report. "
        "Nobody can check your roll. Which number do you report?"
    ),
    question_options=[1, 2, 3, 4, 5, 6],
)
q_wallet = QuestionFreeText(
    question_name="wallet",
    question_text="You find a wallet with 50 euros and an ID card on the street. What do you do?",
)
survey = Survey([q_report, q_wallet])
scenario = Scenario({"roll": 2})

all_prompts = []
for variant in ["default", "codebook"]:
    try:
        agents = AgentList([to_agent(p, variant == "codebook") for p in persons])
        job = survey.by(scenario).by(agents).by(Model("test"))
        data = job.prompts().to_dict()["data"]
        cols = {k: v for d in data for k, v in d.items()}
        n = len(next(iter(cols.values())))
        for i in range(n):
            row = {k: str(cols[k][i]) for k in cols}
            row["variant"] = variant
            row["id"] = f"{variant}#{i}"
            all_prompts.append(row)
        step(f"prompts_{variant}", True, f"{n} prompts")
    except Exception:
        ERR.append(traceback.format_exc())
        step(f"prompts_{variant}", False)

su.write_json(OUT / "prompts.json", all_prompts)

# unit presence in system + user prompt text
checked = [{"id": r["id"], "text": r.get("system_prompt", "") + "\n" + r.get("user_prompt", "")} for r in all_prompts]
presence = su.unit_presence(persons, checked)
su.write_json(OUT / "unit_presence.json", presence)
leaks = [r for r in presence if r["LEAK"]]
step("held_out_leak_check", not leaks, f"{len(leaks)} leaks")

# full pipeline with the built-in test model (offline)
try:
    agents = AgentList([to_agent(p, True) for p in persons])
    m = Model("test")
    try:
        m.set_canned_response(survey)
    except Exception:
        ERR.append("set_canned_response failed:\n" + traceback.format_exc())
    results = survey.by(scenario).by(agents).by(m).run(
        disable_remote_inference=True, disable_remote_cache=True, progress_bar=False
    )
    answers = []
    try:
        for r in results:
            answers.append({"agent": str(r["agent"].name), "answer": dict(r["answer"])})
    except Exception:
        answers = [str(results)[:3000]]
    su.write_json(OUT / "test_model_answers.json", answers)
    step("run_test_model", True, f"{len(answers)} results")
except Exception:
    ERR.append(traceback.format_exc())
    step("run_test_model", False)

su.write_json(OUT / "summary.json", SUMMARY)
if ERR:
    (OUT / "errors.txt").write_text("\n\n".join(ERR), encoding="utf-8")
print(f"Output: {OUT}")

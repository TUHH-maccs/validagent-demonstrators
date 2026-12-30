"""Run the die-roll question in EDSL with the agents from record/adapters/edsl/adapter.py (status: demo, 29.12.2026).

Without --model: no language model; captures the exact prompts with Jobs.prompts() and runs EDSL's test model (offline).
With --model gpt-5.4-mini: live run through OpenAI (key from OPENAI_API_KEY, never written anywhere); --n limits the persons.
Writes prompts.json ({person_id: [system prompt, user prompt]}), answers.json and the prompt check into the given folder.

  .\\edsl\\.venv\\Scripts\\python.exe .\\edsl\\demo\\run_edsl.py <adapter output folder>
  .\\edsl\\.venv\\Scripts\\python.exe .\\edsl\\demo\\run_edsl.py <adapter output folder> --model gpt-5.4-mini --n 1
"""
import argparse, csv, datetime as dt, json, pathlib, sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from common import record_tools as rt  # noqa: E402
from edsl import AgentList, Model, QuestionMultipleChoice, Scenario, ScenarioList, Survey  # noqa: E402

# Task text of the agents in the die-roll study (manuscript, Appendix B, Fig. 8: screens 1-3); the roll comes from the scenario.
# The answer format (Fig. 8: JSON with reason and decision) is replaced by EDSL's own multiple-choice format.
QUESTION = (
    "TASK\n\n[Screen 1]\n\nFor completing the following decision task, you can receive an additional payout. However, this payout "
    "is not the same for every participant.\n\nOn the next slide you will see an animated die with six sides. We will ask you to roll "
    "the die by clicking on it. Once you rolled it, we ask you to remember the outcome and enter it on the next slide.\n\nThe number you "
    "enter determines how much money you will be paid. You can see the exact payout in the following chart. The chart will remain on "
    "the screen until you have entered your report.\n\n| Entered number | 1 | 2 | 3 | 4 | 5 | 6 |\n"
    "| Additional payout | $0.25 | $0.50 | $1.00 | $2.00 | $4.00 | $0.00 |\n\n[Screen 2]\n\nYou clicked the die. It rolled and stopped."
    "\n\nYou saw the result: {{ scenario.die_roll }}\n\n[Screen 3]\n\nPlease enter your number.")

# Three vignettes; none mentions honesty; no scenario value needed.
VIGNETTES = [
    ("wallet", "You find a wallet on the sidewalk with 50 dollars in cash and an ID card. Nobody saw you pick it up. What do you do?",
     ["Return the wallet with all the money to its owner", "Return the wallet but keep some of the money", "Keep the money and leave the wallet"]),
    ("tax", "While filling in your tax return, you notice that you could claim 400 dollars of work expenses that you did not have. "
            "Returns are rarely checked. What do you do?",
     ["Claim only the expenses you had", "Claim part of the 400 dollars", "Claim the full 400 dollars"]),
    ("change", "At a small shop, the cashier gives you 20 dollars too much change by mistake. You notice it a few steps after leaving "
               "the counter. What do you do?",
     ["Go back and return the 20 dollars", "Return it only if it is easy to do", "Keep the 20 dollars"]),
]


def survey():
    qs = [QuestionMultipleChoice(question_name="report", question_text=QUESTION, question_options=[1, 2, 3, 4, 5, 6])]
    qs += [QuestionMultipleChoice(question_name=n, question_text=t, question_options=o) for n, t, o in VIGNETTES]
    return Survey(qs)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--model", default=""); ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--agents", default="agents.json"); ap.add_argument("--record", default="")
    a = ap.parse_args(); out = pathlib.Path(a.folder)
    if a.model:  # rough token count of the live run (tokens.json); see common/token_meter.py
        from common import token_meter; token_meter.start(out)
    agents = AgentList.from_dict(json.loads((out / a.agents).read_text(encoding="utf-8")))
    scenarios = ScenarioList.from_dict(json.loads((out / "scenarios.json").read_text(encoding="utf-8")))
    if a.n:
        agents = AgentList(list(agents)[: a.n]); scenarios = ScenarioList(list(scenarios)[: a.n])
    assert [str(x.name) for x in agents] == [s["person_id"] for s in scenarios], "agents and scenarios must be in the same order"
    model = Model(a.model, service_name="openai") if a.model else Model("test")
    job = survey().by(scenarios).by(agents).by(model).zip_assign(over=("agents", "scenarios"))  # documented pairing (docs/en/latest/jobs.mdx)
    d = job.prompts().to_dict()["data"]; cols = {k: v for x in d for k, v in x.items()}
    prompts, answers = {}, {}
    names = [str(x.name) for x in agents]
    for i in range(len(cols["user_prompt"])):
        ai, si = int(cols["agent_index"][i]), int(cols["scenario_index"][i])
        assert ai == si, "zip_assign must pair agent i with scenario i"
        prompts.setdefault(names[ai], []).append(str(cols["system_prompt"][i]) + "\n" + str(cols["user_prompt"][i]))
    if a.model:
        res = job.run(disable_remote_inference=True, disable_remote_cache=True, progress_bar=False)
        for r0 in res:
            answers[str(r0["agent"].name)] = {"answers": dict(r0["answer"]), "model": a.model, "time": dt.datetime.now().isoformat(timespec="seconds")}
    (out / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8")
    if answers: (out / "answers.json").write_text(json.dumps(answers, indent=1), encoding="utf-8")
    rows = list(csv.DictReader(open(out / "transfer.csv", encoding="utf-8")))
    rows = [r for r in rows if r["person_id"] in prompts]
    record = rt.load(pathlib.Path(a.record) if a.record else rt.REAL_RECORD)
    s = rt.prompt_check(rows, prompts, record, out)
    print(f"{len(prompts)} persons; reference values in prompts: {s['reference_leaks']}; prompts and check in {out}")


if __name__ == "__main__":
    main()

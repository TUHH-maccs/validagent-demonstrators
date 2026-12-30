"""Shared part of the three adapters: read a record, classify entries, word them, report, check prompts (status: demo, 21.12.2026).

Python standard library only, so that every framework environment can import it. Rules: docs/RECORD_FORMAT_v6.md and
docs/ADAPTERS.md. The same wording is used in all adapters, so that only the framework differs.
"""
from __future__ import annotations

import collections
import csv
import json
import pathlib
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
REAL_RECORD = REPO / "record" / "dieroll_157.json"
INVENTED_RECORD = REPO / "_dev" / "personas" / "synthetic" / "record_invented_v1.json"  # not in git

# what an adapter does with an entry (report)
UNCHANGED, REWORDED, SIMPLIFIED, LEFT_OUT, HELD_BACK, MOVED = "unchanged", "reworded", "simplified", "left out", "held back", "moved to the situation"


def load(path: str | pathlib.Path) -> dict:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def kind(variable: dict, entry: Any) -> str:
    """'none' (no value), 'nonsubstantive' (answer off the scale) or 'scale' (record format v6, one rule for all types)."""
    if entry is None:
        return "none"
    if isinstance(entry, str) and entry in ((variable.get("options") or {}).get("nonsubstantive") or []):
        return "nonsubstantive"
    return "scale"


def lead(variable: dict, show_range: bool = False, describe: str = "label") -> str:
    """Text before the value. describe='label' (EDSL, 21.12.): the label, with the scale for numbers if asked for; for a text the
    question, because the text is an answer to it. describe='question': the question if there is one, otherwise the label."""
    if variable.get("question") and (describe == "question" or variable["type"] == "text"):
        return variable["question"]
    text = variable["label"]
    o = variable.get("options") or {}
    if show_range and variable["type"] == "number" and {"lowest", "highest"} <= set(o):
        text += f", scale {fmt(o['lowest'])}\u2013{fmt(o['highest'])}"
    return text


def fmt(x: Any) -> str:
    if isinstance(x, float):
        return repr(x)  # as Python and the frameworks print it (1.0, 4.25)
    if isinstance(x, list):
        return ", ".join(fmt(y) for y in x)
    return str(x)


def line(variable: dict, entry: Any, show_range: bool = False, describe: str = "label") -> str:
    """'<label or question>: <value>'."""
    return f"{lead(variable, show_range, describe)}: {fmt(entry)}"


def person_name(record: dict, person: dict, name_variable: str | None = "name") -> tuple[str, bool]:
    """Name for frameworks that need one: the variable 'name' if the record has it, else the person id.
    Returns (name, set_by_adapter)."""
    if name_variable and name_variable in record["variables"]:
        v = person["values"].get(name_variable)
        if isinstance(v, str) and v.strip():
            return v, False
    return person["id"], True  # the id as name: a functional solution when the record has no name (23.12.2026; before: 'Person <number>')


def form(variable: dict, name: str, show_range: list, describe: str = "label") -> str:
    """How a value is put into a text: for the transfer report."""
    if variable.get("question") and (describe == "question" or variable["type"] == "text"):
        return "line '<question>: <value>'"
    o = variable.get("options") or {}
    if name in show_range and variable["type"] == "number" and {"lowest", "highest"} <= set(o):
        return "line '<label>, scale <lowest>-<highest>: <value>'"
    return "line '<label>: <value>'"


def plan(record: dict, settings: dict) -> list[dict]:
    """Decide for every person and variable what reaches the framework. Framework-free.

    settings: {"show_range": [variables], "describe": "label" | "question"}
    Returns rows {person_id, variable, use, kind, action, target, text_sent, reason}; 'target' is filled by the adapter.
    """
    rows = []
    for p in record["persons"]:
        for name, var in record["variables"].items():
            entry = p["values"][name]
            k = kind(var, entry)
            u = var["use"]
            row = {"person_id": p["id"], "variable": name, "use": u, "kind": k, "action": "", "target": "", "text_sent": "", "reason": ""}
            if u in ("comparison", "reference"):  # "reference" = earlier name of "comparison" (until 23.12.2026)
                row.update(action=HELD_BACK, reason="use: comparison (never reaches the agent)")
            elif u == "documentation":
                row.update(action=LEFT_OUT, reason="use: documentation (not meant for the agent)")
            elif k == "none":
                row.update(action=LEFT_OUT, reason="no value")
            elif k == "nonsubstantive":
                row.update(action=LEFT_OUT, reason=f"answer off the scale: {entry}")
            elif u == "situation":
                row.update(action=MOVED, text_sent=fmt(entry), reason="use: situation (part of the task, not of the persona)")
            else:
                row.update(action=REWORDED, text_sent=line(var, entry, name in settings.get("show_range", []), settings.get("describe", "label")),
                           reason="worded as '<label or question>: <value>'")
            rows.append(row)
    return rows


def write_report(rows: list[dict], set_by_adapter: list[dict], out: pathlib.Path, header: dict) -> dict:
    """entries.csv (one row per person and variable, for the prompt check) and report.json / report.md (by variable)."""
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "entries.csv", "w", encoding="utf-8", newline="") as fh:
        cols = list(dict.fromkeys(k for r in rows for k in r))  # all keys, also those only some rows have
        w = csv.DictWriter(fh, fieldnames=cols, restval=""); w.writeheader(); w.writerows(rows)
    by_var: dict = collections.OrderedDict()
    for r in rows:
        v = by_var.setdefault(r["variable"], {"use": r["use"], "target": collections.Counter(), "actions": collections.Counter()})
        v["actions"][f"{r['action']} ({r['reason']})"] += 1
        if r["target"]:
            v["target"][r["target"]] += 1
    rep = {**header, "persons": len({r["person_id"] for r in rows}),
           "variables": {k: {"use": v["use"], "target": dict(v["target"]), "actions": dict(v["actions"])} for k, v in by_var.items()},
           "set_by_adapter": set_by_adapter}
    (out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    md = [f"# Transfer report: {header.get('framework')} ({header.get('adapter')})", "",
          f"Record: {header.get('record')} - persons: {rep['persons']} - date: {header.get('date')}", "",
          "| variable | use | where it went | what happened (persons) |", "|---|---|---|---|"]
    for k, v in rep["variables"].items():
        md.append(f"| {k} | {v['use']} | {', '.join(v['target']) or '-'} | " + "; ".join(f"{a}: {n}" for a, n in v["actions"].items()) + " |")
    md += ["", "Set by the adapter (not in the record):", ""] + [f"- {s['what']}: {s['value']} ({s['why']})" for s in set_by_adapter]
    (out / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return rep


def prompt_check(rows: list[dict], prompts: dict[str, list[str]], record: dict, out: pathlib.Path) -> dict:
    """Is every text_sent in the captured prompts of its person, and does anything held back show up?

    prompts: {person_id: [prompt texts of all calls for this person]}.
    A held-back value is searched for in its worded form ('<question or label>: <value>'), by its label and by the variable name,
    because a bare number such as '4' cannot be searched for. The result goes to prompt_check.json / .md."""
    V = record["variables"]; res = collections.OrderedDict(); leaks = []
    for r in rows:
        texts = prompts.get(r["person_id"], [])
        v = res.setdefault(r["variable"], {"sent": 0, "found": 0, "not_found": [], "held_back_or_left_out": 0, "appeared": []})
        if r["text_sent"]:
            v["sent"] += 1
            if any(r["text_sent"] in t for t in texts): v["found"] += 1
            else: v["not_found"].append(r["person_id"])
        else:
            v["held_back_or_left_out"] += 1
            var = V[r["variable"]]; entry = next(p for p in record["persons"] if p["id"] == r["person_id"])["values"][r["variable"]]
            keys = [f"'{r['variable']}'", f'"{r["variable"]}"', f"{r['variable']}:"]  # the name as a key, not as part of a word
            needles = ([line(var, entry)] if entry is not None else []) + [var["label"]] + keys
            hit = [n for n in needles if any(n in t for t in texts)]
            if hit:
                v["appeared"].append({"person": r["person_id"], "as": hit[0]})
                if r["use"] in ("comparison", "reference"): leaks.append((r["person_id"], r["variable"], hit[0]))
    summary = {"persons_with_prompts": len(prompts), "reference_leaks": len(leaks),
               "variables": {k: {**v, "not_found": v["not_found"][:10], "appeared": v["appeared"][:10]} for k, v in res.items()}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompt_check.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    md = ["# Prompt check", "", f"Persons with captured prompts: {len(prompts)} - comparison values in prompts: {len(leaks)}", "",
          "| variable | sent | found in prompts | not sent | appeared although not sent |", "|---|---|---|---|---|"]
    for k, v in res.items():
        md.append(f"| {k} | {v['sent']} | {v['found']} | {v['held_back_or_left_out']} | {len(v['appeared'])} |")
    (out / "prompt_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return summary


def flat_table(record: dict, path: pathlib.Path) -> None:
    """The record as a plain table (one column per variable, entries as they are): input of the transfer WITHOUT record and adapter."""
    cols = ["id"] + list(record["variables"])
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(cols)
        for p in record["persons"]:
            w.writerow([p["id"]] + ["" if p["values"][c] is None else fmt(p["values"][c]) for c in cols[1:]])

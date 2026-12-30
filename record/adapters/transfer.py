"""Shared part of the adapters: apply the rules of a mapping to a record and write the transfer report (Python standard library).

A mapping has three parts: "adapter" (what the adapter is for), "framework_variables" (what the framework expects) and
"transfer" (the rules). Rules, applied in their order:
  {"from": "id", "to": F}                     the person id
  {"value": X, "to": F}                       a fixed value
  {"from": V, "to": F}                        the value unchanged
  {"from": V, "to": F, "values": {...}}       translated; a value not listed has no counterpart and is withheld
  {"from": [V, ...], "to": F, "scale": [...]} several variables as '<label or question>: <value>' (a text field) or as
                                              {variable: value} with the label in "describe in" (a dict field)
  {"from": V, "to": F, "text": "..."}         the value in a sentence; {year} = "year of data" minus the value
"use": a rule passes only variables with use "agent", or the use it names; never use "comparison".
"""
import collections, json, pathlib

RESULTS = ["passed on", "missing", "non-answer", "withheld"]


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def fmt(x):
    return repr(x) if isinstance(x, float) else ", ".join(fmt(y) for y in x) if isinstance(x, list) else str(x)


def lead(v, scale):
    if v["type"] == "text":
        return v["question"]
    o = v.get("options") or {}
    return v["label"] + (f", scale {fmt(o['lowest'])}\u2013{fmt(o['highest'])}" if scale else "")


def form(v, scale):
    return "with question" if v["type"] == "text" else "with label and scale" if scale else "with label"


def apply(record, mapping, rules):
    """Returns ({person_id: {field: value}}, rows); one row per person, rule and variable (used for the report and the prompt check)."""
    V, FV = record["variables"], mapping["framework_variables"]
    inputs, rows = {}, []
    for p in record["persons"]:
        inp = {}
        for i, r in enumerate(rules):
            names = r["from"] if isinstance(r.get("from"), list) else [r.get("from")]
            for n in names:
                if n not in V and n not in (None, "id"): continue  # not in this record
                row = {"person_id": p["id"], "rule": i, "variable": n or "", "use": V[n]["use"] if n in V else "", "field": r["to"], "text_sent": ""}
                rows.append(row)
                if n is None or n == "id":
                    inp[r["to"]] = r["value"] if n is None else p["id"]; row["result"] = "passed on"; continue
                x, v = p["values"][n], V[n]
                if v["use"] == "comparison" or v["use"] != r.get("use", "agent"):
                    row["result"] = "withheld"; continue
                if x is None or x in (v.get("options") or {}).get("nonsubstantive", []):
                    row["result"] = "missing" if x is None else "non-answer"; continue
                if "values" in r and x not in r["values"]:
                    row.update(result="withheld", no_counterpart=x); continue
                row["result"] = "passed on"
                ftype = FV[r["to"]]["type"]
                if isinstance(r.get("from"), list) and ftype.startswith("dict"):  # {variable: value}, the label described elsewhere
                    inp.setdefault(r["to"], {})[n] = x
                    inp.setdefault(r["describe in"], {})[n] = lead(v, n in r.get("scale", []))
                    row["text_sent"] = f"{lead(v, n in r.get('scale', []))}: {fmt(x)}"
                elif isinstance(r.get("from"), list) or "text" in r:  # one line or sentence
                    t = r["text"].format(value=fmt(x), year=int(r.get("year of data", 0) - x) if isinstance(x, (int, float)) else "") if "text" in r \
                        else f"{lead(v, n in r.get('scale', []))}: {fmt(x)}"
                    if ftype.startswith("dict"): inp.setdefault(r["to"], {})[n] = x
                    else: inp.setdefault(r["to"], []).append(t)
                    row["text_sent"] = t
                else:
                    inp[r["to"]] = r["values"][x] if "values" in r else x
                    s = fmt(FV[r["to"]].get("shown as", {}).get(inp[r["to"]], inp[r["to"]]))
                    row["text_sent"] = s.lower() if FV[r["to"]].get("shown in lower case") else s
        used = {n for r in rules for n in (r["from"] if isinstance(r.get("from"), list) else [r.get("from")])}
        rows += [{"person_id": p["id"], "rule": -1, "variable": n, "use": v["use"], "field": "", "text_sent": "", "result": "withheld"}
                 for n, v in V.items() if n not in used]  # no rule for this variable
        inputs[p["id"]] = inp
    return inputs, rows


def report(record, mapping, rules, rows, title_route=""):
    """The transfer report as text: the record and the framework, then one line per rule and variable, then the variables no rule uses."""
    d, a, V, N = record["dataset"], mapping["adapter"], record["variables"], len(record["persons"])
    head = [("Record", d["title"]), ("Version", d["version"]), ("Licence", d["license"]), ("Reference", d["reference"]), ("Persons", N),
            ("Adapter", f"{a['name']}, version {a['version']}"), ("Framework", a["framework"]), ("Input", a["input"] + title_route)]
    L = ["Transfer report", ""] + [f"{k + ':':<11}{v}" for k, v in head] + [""]
    fw = a["framework"].split()[0]
    table = [["Variable", "Use", f"Field in {fw}", "Form", "Passed on", "Missing", "Non-answer", "Withheld"]]
    c = collections.defaultdict(collections.Counter)
    for r in rows: c[(r["rule"], r["variable"])][r["result"]] += 1
    notes = []
    for (i, n), k in c.items():
        if i < 0:
            table.append([n, V[n]["use"], "–", "–", 0, "–", "–", k["withheld"]]); continue
        r = rules[i]
        if n in ("", "id") or r.get("added"):
            what = r.get("added") or r["to"].replace("_", " ")
            how = "from the identifier" if n == "id" else f"from {n}" if n else ("empty" if r["value"] == "" else f"set to {r['value']}")
            table.append([f"Added: {what}", "", r["to"], how, k["passed on"], "", "", ""]); continue
        how = "unchanged" if not isinstance(r.get("from"), list) and "values" not in r and "text" not in r else "translated" if "values" in r \
            else "in a sentence of the task" if "text" in r else form(V[n], n in r.get("scale", []))
        table.append([n, V[n]["use"], r["to"], how] + [k[x] for x in RESULTS[:3]] + [k["withheld"] or "–"])
        if "describe in" in r and n == r["from"][-1]:
            table.append([f"Added: {r['describe in']}", "", r["describe in"], "label or question of each variable", N, "", "", ""])
        nc = collections.Counter(x["no_counterpart"] for x in rows if x["rule"] == i and x["variable"] == n and "no_counterpart" in x)
        for val, m in nc.items():
            exp = mapping["framework_variables"][r["to"]].get("values")
            notes.append(f"{n} -> {r['to']}: withheld for {m} persons; the value '{val}' has no counterpart in {fw}" + (f" ({', '.join(exp)})" if exp else ""))
    w = [max(len(str(row[j])) for row in table) for j in range(len(table[0]))]
    for k, row in enumerate(table):
        L.append("  ".join(str(x).ljust(w[j]) if j < 4 else str(x).rjust(w[j]) for j, x in enumerate(row)).rstrip())
        if k == 0: L.append("-" * len(L[-1]))
    return "\n".join(L + ([""] + notes if notes else [])) + "\n"


def write(out, record, mapping, rules, rows, name="report.txt", title_route=""):
    import csv
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(report(record, mapping, rules, rows, title_route), encoding="utf-8")
    with open(out / name.replace("report", "transfer").replace(".txt", ".csv"), "w", newline="", encoding="utf-8") as fh:  # for the prompt check
        cols = ["person_id", "variable", "use", "field", "result", "text_sent"]
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader()
        w.writerows(r for r in rows if r["variable"] in record["variables"] and not (r["rule"] >= 0 and rules[r["rule"]].get("added")))

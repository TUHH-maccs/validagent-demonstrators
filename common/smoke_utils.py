"""Helpers for the smoke tests (status: smoke, 11.12.2026).

Framework-free, Python standard library only, so every framework environment can import it.
Provides: loading the synthetic persons, an output folder under runs/, JSON writing, and a simple
check which person units appear in which captured prompts (and whether a held-out unit leaked).
"""

from __future__ import annotations

import datetime as _dt
import json
import pathlib
import platform
import sys
from typing import Any, Iterable

REPO = pathlib.Path(__file__).resolve().parents[1]


def load_persons() -> list[dict[str, Any]]:
    path = REPO / "personas" / "synthetic" / "smoke_persons.json"
    return json.loads(path.read_text(encoding="utf-8"))["persons"]


def units_by_id(person: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {u["unit_id"]: u for u in person["units"]}


def value(person: dict[str, Any], unit_id: str) -> Any:
    return units_by_id(person)[unit_id]["value"]


def out_dir(kind: str, framework: str) -> pathlib.Path:
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    d = REPO / "runs" / kind / framework / stamp
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_json(path: pathlib.Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def environment_info() -> dict[str, Any]:
    return {"python": sys.version, "executable": sys.executable, "platform": platform.platform()}


def _needle(unit: dict[str, Any]) -> str | None:
    """Text to search for: the value as string; None for missing or very short values (ambiguous)."""
    v = unit.get("value")
    if v is None:
        return None
    s = str(v)
    return s if len(s) >= 3 else None


def unit_presence(persons: Iterable[dict[str, Any]], prompts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For every unit of every person: in which captured prompts does its value occur?

    prompts: list of {"id": ..., "text": ...}. Short or missing values are reported as 'not_checkable'.
    A held-out unit found in any prompt is flagged as a leak.
    """
    rows = []
    for p in persons:
        for u in p["units"]:
            needle = _needle(u)
            if needle is None:
                found = None
            else:
                found = [pr["id"] for pr in prompts if needle.lower() in str(pr["text"]).lower()]
            held_out = u.get("evaluation_role") == "held_out"
            rows.append({
                "person_id": p["person_id"],
                "unit_id": u["unit_id"],
                "value": u.get("value"),
                "missingness": u.get("missingness"),
                "evaluation_role": u.get("evaluation_role"),
                "status": "not_checkable" if found is None else ("found" if found else "not_found"),
                "found_in": found or [],
                "LEAK": bool(held_out and found),
            })
    return rows

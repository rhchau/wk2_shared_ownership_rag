"""Deterministic, single-revision downloads."""

import json
import re
from dataclasses import asdict
from decimal import Decimal

from .calculator import LIMITS, calculate, money
from .sheets import CATALOG, CONTEXT, display


def escape(text):
    return re.sub(r"([\\|\[\]()*_\x60<>!#&~$])", r"\\\1", " ".join(text.splitlines()))


def unit(key):
    return {"usd_pair": "USD", "percent_pair": "%"}.get(CATALOG[key]["type"], "choice")


def downloads(sheet):
    if sheet.revision < 1:
        raise ValueError("Save a revision before exporting.")
    results = calculate(sheet)
    record = {
        "sheet": asdict(sheet), "term_units": {k: unit(k) for k in CATALOG},
        "illustrations_usd": {k: asdict(r) for k, r in results.items()},
        "limitations": LIMITS,
    }
    lines = [f"# {escape(sheet.name)}", "",
             f"Non-binding draft · Revision {sheet.revision} · Schema {sheet.schema_version} · USD",
             "", f"Sheet ID \x60{sheet.sheet_id}\x60 · Saved {sheet.updated_at}", "",
             f"Primary residence · A — {escape(sheet.participants['A'])} · B — {escape(sheet.participants['B'])}",
             "", "## Terms", "", "| ID | Term | Unit | Status | Value | Note |",
             "| --- | --- | --- | --- | --- | --- |"]
    for key, definition in CATALOG.items():
        item = sheet.terms[key]
        lines.append(f"| {key} | {definition['name']} | {unit(key)} | {item.status} | "
                     f"{display(key, item)} | {escape(item.note)} |")
    lines += ["", "## Assumptions", "", "| Field | Period | Status | Value | Unit |",
              "| --- | --- | --- | --- | --- |"]
    for key, (name, period) in CONTEXT.items():
        item = sheet.context[key]
        lines.append(f"| {name} | {period} | {item.status} | {item.value or 'Not specified'} | {item.unit} |")
    if sheet.demo_rates:
        lines += ["", "### Classroom rates", "",
                  "Rates apply to the assumed sale price. Recurring rates are annual. "
                  "A zero loan overrides the financing amount to zero.", ""]
        for key in CONTEXT:
            if key in sheet.demo_rates:
                lines.append(f"- {CONTEXT[key][0]} — {Decimal(sheet.demo_rates[key])/100:.2f}%")
    lines += ["", "## Illustrations in USD", "", LIMITS, "",
              "Recurring categories are monthly. Round A to cents half-up and give B the balance. "
              "A dash indicates an unavailable or unallocated amount.", "",
              "| Measure | Status | Total | A | B | Calculation |", "| --- | --- | ---: | ---: | ---: | --- |"]
    for r in results.values():
        lines.append(f"| {r.label} | {r.status} | {money(r.total)} | {money(r.a)} | {money(r.b)} | {r.formula} |")
    return "\n".join(lines) + "\n", json.dumps(record, default=str, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

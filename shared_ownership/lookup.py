"""Resolve a narrow set of explicit term questions against one saved revision."""

import re

from .sheets import CATALOG, CONTEXT, display

WORDS = {
    "ACQ-01": "capital|contributions?|contribute(?:d|s)?|down payment",
    "ACQ-02": "financing|mortgage|principal and interest",
    "ACQ-03": "equity|ownership percentage|ownership split|ownership share",
    "TEN-01": "occupancy|occupy|lives? (?:there|here|in the (?:home|house))",
    "TEN-02": "carrying|property taxes|hoa|insurance",
    "TEN-03": "maintenance|repairs?|landscaping",
    "TEN-04": "improvements?|approval|renovations?|remodels?",
    "TEN-05": "usage|utilities|electricity|internet",
    "DIS-01": "transfer|transfers",
    "DIS-02": "exit|buyout",
    "DIS-03": "proceeds|sale profits?",
}


def resolve(question):
    text = question.lower()
    ids = set(re.findall(r"\b[A-Z]{3}-\d{2}\b", text.upper()))
    matches = ids or {k for k, pattern in WORDS.items()
                      if re.search(rf"\b({pattern})\b", text)}
    if not ids and not re.search(r"\b(split|allocation|percent|percentage|share)\b", text):
        amounts = {k for k, (name, period) in CONTEXT.items()
                   if period != "monthly" and name.lower().removeprefix("hypothetical ").removeprefix("assumed ") in text}
        if re.search(r"\b(monthly|total|budget|amount)\b", text):
            amounts.update(k for k, term in {"financing": "ACQ-02", "carrying": "TEN-02",
                                             "maintenance": "TEN-03", "usage": "TEN-05"}.items()
                           if term in matches)
        if len(amounts) == 1 and len(matches) <= 1:
            return amounts.pop()
        if amounts:
            raise ValueError("Please ask about one assumption at a time.")
    if len(matches) != 1 or not matches.issubset(CATALOG):
        raise ValueError("Please specify one term by name or ID, or select a field below.")
    return matches.pop()


def fact(sheet, key):
    if key in CATALOG:
        label = f"{key} · {CATALOG[key]['name']}"
        item = sheet.terms[key]
    else:
        label = CONTEXT[key][0]
        item = sheet.context[key]
    source = f"{sheet.name} · {sheet.sheet_id} · revision {sheet.revision} · {label}"
    if item.status != "confirmed":
        return f"{source}\nNo confirmed value ({item.status})."
    note = f"\nNote: {item.note}" if getattr(item, "note", "") else ""
    return f"{source}\nConfirmed: {display(key, item)}{note}"

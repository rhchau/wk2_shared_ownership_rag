"""Local guidance and candidate parsing for the active draft or selected snapshots."""

import re
from decimal import Decimal, localcontext

from . import calculator, lookup
from .sheets import CATALOG, CONTEXT, INPUTS, Term, assumption_preview, display, rows, validate_term

FIELDS = [*CATALOG, *INPUTS]
PROMPTS = {
    "ACQ-01": "How much will each owner contribute toward the purchase, excluding closing costs?",
    "ACQ-02": "How will A and B split monthly principal and interest, excluding escrow?",
    "ACQ-03": "What ownership percentage would each person like to propose?",
    "TEN-01": "Who will live in the home? Choose the level of access for each owner.",
    "TEN-02": "How will you divide property taxes, HOA fees and property insurance?",
    "TEN-03": "How will you share repairs and upkeep outside services covered by the HOA?",
    "TEN-04": "Who should approve a major improvement? You can leave that decision open.",
    "TEN-05": "How will you divide utilities and shared internet?",
    "DIS-01": "What transfer conditions, if any, would each person propose?",
    "DIS-02": "Would you propose a joint sale, explore a buyout or leave the exit undecided?",
    "DIS-03": "What split would you propose for positive net sale proceeds?",
}


def field_name(key):
    return f"{key} · {CATALOG[key]['name']}" if key in CATALOG else CONTEXT[key][0]


def prompt(key):
    if key in CATALOG:
        return PROMPTS[key]
    return {"purchase_price": "What is the purchase price?",
            "sale_price": "What assumed sale price should we use?",
            "payoff": "What mortgage payoff do you assume at sale?"}[key]


def next_field(sheet, current):
    start = FIELDS.index(current) + 1
    items = sheet.terms | sheet.context
    for key in FIELDS[start:] + FIELDS[:start - 1]:
        if items[key].status == "unanswered":
            return key
    return None


def summary(sheet, other=None, missing=False):
    if other:
        comparison = list(rows(sheet, other))
        different = [r["Field"] for r in comparison if r["Comparison"] == "Different"]
        pending = [r["Field"] for r in comparison if r["Comparison"] == "Unresolved"]
        changes = "Different confirmed fields: " + (", ".join(different) or "none")
        return ("" if missing else changes + "\n") + "Unresolved on at least one side: " + (
            ", ".join(pending) or "none")
    items = sheet.terms | {k: sheet.context[k] for k in INPUTS}
    return "\n".join(
        title + ": " + (", ".join(field_name(k) for k, v in items.items()
                                  if v.status == status) or "none")
        for title, status in [("Awaiting confirmation", "proposed"), ("Unanswered", "unanswered")]
    )


def local_answer(question, sheet, active, other=None, editing=False):
    text = question.lower().strip().rstrip("?.!")
    if re.search(r"\b(missing|unresolved|unanswered|incomplete|left to do|pending)\b", text):
        return summary(sheet, other, missing=True)
    term_question = re.search(r"\b(splits?|allocations?|percent(?:age)?s?|shares?|explain|means?|define)\b|%", text)
    if not editing and not term_question:
        monthly = r"\bmonthly\b|\bper month\b"
        categories = [k for k, term in calculator.EXPENSES.items()
                      if re.search(rf"\b({lookup.WORDS[term]})\b", text)]
        if len(categories) > 1 and re.search(monthly, text):
            return "Ask about one monthly category or ask for the monthly total."
        for result_key, pattern in [
            *((k, monthly) for k in categories),
            ("annual", r"annual (costs|total|obligations)|per year"),
            ("monthly", r"monthly (costs|total|obligations)|per month"),
            ("sale", r"net (sale )?proceeds|sale outcome|sale deficit"),
            ("funding", r"funding (check|gap)|fully funded"),
        ]:
            if re.search(pattern, text):
                if result_key == "annual" and categories:
                    return "Ask for that category per month. The annual total covers all allocated categories."
                lines = []
                for record in (sheet, other):
                    if record:
                        r = calculator.calculate(record)[result_key]
                        lines.append(f"{record.name} · {record.sheet_id[:8]} r{record.revision} · {r.label} (USD)\n"
                                     f"{r.status} · Total {calculator.money(r.total)} · A {calculator.money(r.a)}"
                                     f" · B {calculator.money(r.b)}\n{r.formula or ''}")
                if other:
                    lines.append("Each figure uses its own saved inputs. Check the comparison basis before using differences.")
                return "\n\n".join(lines)
    try:
        key = lookup.resolve(question)
    except ValueError:
        if other and re.fullmatch(r"(what('s| is)? (different|changed)|how do they differ|what are the differences|"
                                  r"compare( them| both| the drafts)?|show differences|differences)", text):
            return summary(sheet, other)
        if re.fullmatch(r"(what('s| is) (this|it|the current value)|show (this|the current value)|"
                        r"compare this|this term|this field|what did we (select|choose|confirm))", text):
            key = active
        else:
            return ("Name one field or ID, or ask “What's missing?” Select Ask reference cards "
                    "for educational questions.")
    if other:
        row = next(r for r in rows(sheet, other) if r["Field"] == field_name(key))
        return (f"{field_name(key)} · {row['Comparison']}\n"
                f"Left · {sheet.name} r{sheet.revision} · {row['Left']}\n"
                f"Right · {other.name} r{other.revision} · {row['Right']}")
    if editing:
        item = (sheet.terms | sheet.context)[key]
        return f"Working copy · {field_name(key)}\n{display(key, item)} · {item.status}"
    return lookup.fact(sheet, key)


# Parse a single owner at a time when the user provides only part of a pair.
AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"


def dollars(raw):
    if not re.fullmatch(rf"\$?\s*(?:{AMOUNT}|\.[0-9]+)(?:\s*[kK])?", raw):
        raise ValueError("Enter a USD amount such as 100,000 or 100K.")
    value = raw.removeprefix("$").strip().replace(",", "")
    if value.lower().endswith("k"):
        with localcontext() as ctx:
            ctx.prec = len(value) + 4
            amount = Decimal(value[:-1].strip()) * 1000
        value = format(amount, "f")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
    return value


def grouped_dollars(value):
    whole, dot, fraction = value.partition(".")
    return f"{int(whole or '0'):,}{dot}{fraction}"


def missing(term):
    if term and isinstance(term.value, dict):
        return next((p for p in ("A", "B") if term.value[p] is None), None)


def follow_up(key, term, target, skip_note=False):
    owner = missing(term)
    if owner:
        kind = CATALOG[key]["type"]
        expected = {"usd_pair": "contribution in USD", "percent_pair": "percentage",
                    "enum_pair": "choice"}[kind]
        choices = ", ".join(CATALOG[key].get("allowed", []))
        return f"What is {owner}’s {expected}?" + (f" Choose {choices}." if choices else "")
    if not term.note and not skip_note:
        extra = {"TEN-01": "an occupancy note about timing or access",
                 "DIS-01": "a description of any transfer conditions"}.get(key, "a note")
        return (f"All required values are present. Would you like to add {extra}? "
                "Type “Note: …” or “skip”. You can also confirm without a note.")
    return "All required values are present. " + (
        f"Shall we confirm and move to {field_name(target)}?" if target
        else "Confirm this term, then review your draft.")


EXPENSE_TOPICS = {
    "ACQ-02": r"(?:mortgage|financing)(?: payments?)?|principal and interest",
    "TEN-02": r"(?:property )?carrying costs",
    "TEN-03": r"maintenance(?: costs| expenses)?",
    "TEN-05": r"utilities|utility bills|usage costs",
}


def sole_payer(text, key):
    """Full payment applies only to the selected expense category."""
    if key not in EXPENSE_TOPICS:
        return None
    topic = rf"(?:expenses|costs|bills|payments|{EXPENSE_TOPICS[key]})"
    match = re.fullmatch(
        rf"(?:owner )?([ab]) (?:will )?(?:pays?|covers?) (?:for )?"
        rf"(?:everything|(?:all|100%|100 percent)(?: of)?(?: it| (?:the )?{topic})?)",
        " ".join(text.lower().split()),
    )
    return match[1].upper() if match else None


def proposal(text, key, previous=None):
    definition = CATALOG.get(key, {})
    kind = definition.get("type")
    text = text.strip().removesuffix(".")
    if key in INPUTS:
        label = {"purchase_price": "purchase price", "sale_price": "(?:assumed |hypothetical )?sale price",
                 "payoff": "(?:assumed |mortgage )?payoff"}[key]
        match = re.fullmatch(rf"(?:(?:the )?{label}\s*(?:is|:|=)?\s*)?(\$?\s*{AMOUNT}(?:\s*k)?)", text, re.I)
        if not match:
            return None
        return assumption_preview(key, dollars(match[1]))
    options = {v.lower(): v for v in definition.get("allowed", [])}
    if kind == "enum":
        return Term(options[text.lower()], "proposed") if text.lower() in options else None
    if kind not in ("usd_pair", "percent_pair", "enum_pair"):
        return None
    token = {"usd_pair": rf"\$?\s*({AMOUNT}(?:\s*k)?)", "percent_pair": rf"({AMOUNT})%?",
             "enum_pair": "(" + "|".join(map(re.escape, options)) + ")"}[kind]
    verb = r"\s*(?:(?:will\s+)?(?:contribute|pay|put in|take)s?\s+|[:=]\s*|is\s+)?"
    pattern = rf"A{verb}{token}\s*(?:,\s*(?:and\s+)?|and|&)\s*B{verb}{token}"
    match = re.fullmatch(pattern, text, re.I)
    if not match and kind == "percent_pair":
        match = re.fullmatch(rf"{token}\s*/\s*{token}", text)
    payer = sole_payer(text, key)
    if payer:
        values = {owner: "100" if owner == payer else "0" for owner in ("A", "B")}
    elif match:
        values = dict(zip(("A", "B"), match.groups()))
    else:
        owner = missing(previous)
        single = re.fullmatch(rf"([AB]){verb}{token}", text, re.I)
        if single:
            owner, value = single[1].upper(), single[2]
        elif owner and (remaining := re.fullmatch(token, text, re.I)):
            value = remaining[1]
        else:
            return None
        values = previous.value.copy() if previous else {"A": None, "B": None}
        values[owner] = value
    normalize = dollars if kind == "usd_pair" else str.lower
    values = {p: normalize(v) if v else None for p, v in values.items()}
    candidate = Term(values, "proposed")
    validate_term(key, candidate if missing(candidate) else Term(values, "confirmed"))
    return candidate

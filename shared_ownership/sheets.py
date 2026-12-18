"""Draft records, validation and deterministic read-only views."""

import json
import random
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
from uuid import uuid4

from .provider import ROOT

CATALOG = {d["id"]: d for d in json.loads(
    (ROOT / "data/term_catalog.json").read_text(encoding="utf-8"))}
# Attribute, label and period. Only selling costs can use a percentage basis.
INPUTS = ("purchase_price", "sale_price", "payoff")
DEMO_COSTS = ("acquisition_costs", "financing", "carrying", "maintenance", "usage")
CENT = Decimal("0.01")
CONTEXT = {
    "purchase_price": ("Purchase price", "acquisition"),
    "initial_loan": ("Initial loan", "acquisition"),
    "acquisition_costs": ("Acquisition costs", "acquisition"),
    "financing": ("Principal and interest", "monthly"),
    "carrying": ("Carrying costs", "monthly"),
    "maintenance": ("Maintenance costs", "monthly"),
    "usage": ("Usage costs", "monthly"),
    "sale_price": ("Hypothetical sale price", "disposition"),
    "payoff": ("Assumed payoff", "disposition"),
    "selling_cost": ("Selling cost", "disposition"),
}


def now():
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Term:
    value: str | dict[str, str | None] | None = None
    status: str = "unanswered"
    note: str = ""


@dataclass
class Assumption:
    period: str
    value: str | None = None
    status: str = "unanswered"
    unit: str = "USD"


@dataclass
class Sheet:
    name: str
    participants: dict[str, str] = field(default_factory=lambda: {"A": "Alex", "B": "Blair"})
    sheet_id: str = field(default_factory=lambda: uuid4().hex)
    revision: int = 0
    schema_version: int = 1
    currency: str = "USD"
    asset_use: str = "primary_residence"
    status: str = "draft"
    created_at: str = field(default_factory=now)
    updated_at: str = field(default_factory=now)
    terms: dict[str, Term] = field(default_factory=lambda: {k: Term() for k in CATALOG})
    context: dict[str, Assumption] = field(default_factory=lambda: {
        k: Assumption(period) for k, (_, period) in CONTEXT.items()})
    # Hundredths of a percent. Empty for legacy drafts and before sale price entry.
    demo_rates: dict[str, int] = field(default_factory=dict)

    def set_term(self, key, term):
        validate_term(key, term)
        self.terms[key] = term
        if key == "ACQ-01" and self.context["purchase_price"].status == "confirmed":
            self.update_loan()

    def set_context(self, key, item):
        validate_context(key, item)
        self.context[key] = item
        if key == "purchase_price":
            self.update_loan()
        if key == "sale_price":
            if item.status == "confirmed" and not self.demo_rates:
                self.demo_rates = {name: random.randint(1, 100) for name in DEMO_COSTS}
            self.update_costs()

    def update_loan(self):
        loan, _ = loan_details(self)
        self.context["initial_loan"] = (Assumption("acquisition") if loan is None else
                                        Assumption("acquisition", str(loan), "confirmed"))
        if self.demo_rates:
            self.update_costs()

    def update_costs(self):
        sale = self.context["sale_price"].value
        if sale is None:
            for key in (*DEMO_COSTS, "selling_cost"):
                self.context[key] = Assumption(CONTEXT[key][1])
            return
        self.context["selling_cost"] = Assumption("disposition", "2", "confirmed", "%")
        for key, rate in self.demo_rates.items():
            period = CONTEXT[key][1]
            amount = demo_amount(sale, rate, 12 if period == "monthly" else 1)
            if key == "financing" and self.context["initial_loan"].value is not None:
                if Decimal(self.context["initial_loan"].value) == 0:
                    amount = Decimal("0.00")
            self.context[key] = Assumption(period, str(amount), "confirmed")

    def validate(self):
        if (not re.fullmatch("[a-f0-9]{32}", self.sheet_id) or type(self.revision) is not int
                or self.revision < 0 or self.schema_version != 1 or self.currency != "USD"
                or self.asset_use != "primary_residence" or self.status != "draft"):
            raise ValueError("Invalid sheet identity or schema.")
        if (not self.name.strip() or set(self.participants) != {"A", "B"}
                or not all(alias.strip() for alias in self.participants.values())):
            raise ValueError("Enter a draft name and two fictional aliases.")
        if set(self.terms) != set(CATALOG) or set(self.context) != set(CONTEXT):
            raise ValueError("Missing or unknown term or context ID.")
        if not isinstance(self.demo_rates, dict) or (self.demo_rates and (
                set(self.demo_rates) != set(DEMO_COSTS)
                or any(type(v) is not int or not 1 <= v <= 100 for v in self.demo_rates.values())
                or sum(self.demo_rates.values()) + 200 > 1000)):
            raise ValueError("Invalid demo cost rates.")
        for key, term in self.terms.items():
            validate_term(key, term)
        for key, item in self.context.items():
            validate_context(key, item)
        if self.demo_rates:
            check = replace(self, context=self.context.copy())
            check.update_costs()
            if check.context != self.context:
                raise ValueError("Generated costs do not match the sale assumptions.")

    @classmethod
    def from_record(cls, record):
        data = dict(record)
        data.setdefault("demo_rates", {})
        if set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Unexpected draft schema.")
        data["terms"] = {k: Term(**v) for k, v in data["terms"].items()}
        data["context"] = {k: Assumption(**v) for k, v in data["context"].items()}
        sheet = cls(**data)
        sheet.validate()
        return sheet

    def clone(self, name):
        return Sheet(name, participants=self.participants.copy(), demo_rates=self.demo_rates.copy(),
                     terms={k: Term(**asdict(t)) for k, t in self.terms.items()},
                     context={k: Assumption(**asdict(v)) for k, v in self.context.items()})


def loan_details(sheet, purchase=None):
    price = purchase if purchase is not None else sheet.context["purchase_price"].value
    capital = sheet.terms["ACQ-01"]
    if price is None or capital.status != "confirmed":
        return None, "Confirm purchase price and both capital contributions (ACQ-01) to calculate the initial loan."
    a, b = capital.value["A"], capital.value["B"]
    with localcontext() as ctx:
        ctx.prec = len(price) + len(a) + len(b) + 6
        gap = Decimal(price) - Decimal(a) - Decimal(b)
        if gap < 0:
            return None, f"Contributions exceed the purchase price by ${-gap:,.2f}. Check the inputs. Loan left unset."
        loan = gap.quantize(CENT, rounding=ROUND_HALF_UP)
        return loan, (f"Initial loan: ${loan:,.2f} = ${Decimal(price):,.2f} purchase price "
                      f"− ${Decimal(a):,.2f} from A − ${Decimal(b):,.2f} from B.")


def demo_amount(sale, basis_points, periods):
    with localcontext() as ctx:
        ctx.prec = len(sale) + 12
        price = Decimal(sale)
        amount = price * basis_points / 10000 / periods
        # Guard the annual 1% ceiling even when rounding a monthly payment up.
        ceiling = (price / 100 / periods).quantize(CENT, rounding=ROUND_DOWN)
        return min(amount.quantize(CENT, rounding=ROUND_HALF_UP), ceiling)


def cost_summary(sheet):
    """Show one year plus one-time costs, without treating payoff as an expense."""
    sale = sheet.context["sale_price"].value
    if not sheet.demo_rates or sale is None:
        return ""
    with localcontext() as ctx:
        ctx.prec = len(sale) + 12
        price = Decimal(sale)
        selling = (price * Decimal("0.02")).quantize(CENT, rounding=ROUND_HALF_UP)
        total = selling + sum(Decimal(sheet.context[k].value) *
                              (12 if CONTEXT[k][1] == "monthly" else 1) for k in DEMO_COSTS)
        ratio = f"{total * 100 / price:.2f}% of sale price" if price else "zero sale price"
        return (f"Selling cost (2%): ${selling:,.2f}. One-time costs plus one year of recurring costs: "
                f"${total:,.2f} ({ratio}, cap 10%).")


def number(value, percent=False):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", value):
        raise ValueError("Enter a nonnegative decimal without symbols or commas.")
    result = Decimal(value)
    if percent and result > 100:
        raise ValueError("Percentages must be between 0 and 100.")
    return result


def validate_term(key, term):
    if key not in CATALOG or not isinstance(term.note, str):
        raise ValueError("Unknown term or invalid note.")
    if term.status in ("unanswered", "not_applicable"):
        if term.value is not None:
            raise ValueError("An unresolved term cannot have an active value.")
        return
    if term.status not in ("proposed", "confirmed"):
        raise ValueError("Unknown term status.")
    definition = CATALOG[key]
    kind = definition["type"]
    if kind.endswith("_pair"):
        if not isinstance(term.value, dict) or set(term.value) != {"A", "B"}:
            raise ValueError("Provide A and B fields.")
        values = list(term.value.values())
    else:
        values = [term.value]
    if all(v is None for v in values) or (term.status == "confirmed" and None in values):
        raise ValueError("Complete all required values before confirming. Skip to leave unanswered.")
    if kind.startswith("enum"):
        if any(v is not None and v not in definition["allowed"] for v in values):
            raise ValueError("Select a listed option.")
    else:
        percent = kind == "percent_pair"
        amounts = [number(v, percent) for v in values if v is not None]
        if percent and term.status == "confirmed":
            with localcontext() as ctx:
                ctx.prec = max(len(v) for v in values) + 4
                if sum(amounts) != 100:
                    raise ValueError("Confirmed percentages must total exactly 100.")


def validate_context(key, item):
    if (key not in CONTEXT or item.period != CONTEXT[key][1]
            or not (item.unit == "USD" or (key == "selling_cost" and item.unit == "%"))):
        raise ValueError("Unexpected assumption, period or unit.")
    if item.status == "unanswered" and item.value is None:
        return
    if item.status != "confirmed":
        raise ValueError("Confirm or clear the assumption.")
    if number(item.value, item.unit == "%") == 0 and key == "purchase_price":
        raise ValueError("Purchase price must be positive.")


def assumption_preview(key, amount):
    value = Assumption(CONTEXT[key][1], amount, "confirmed")
    validate_context(key, value)
    return replace(value, status="proposed")


def display(key, item):
    if item.value is None:
        return "Not specified"
    if isinstance(item, Assumption):
        return f"{item.value} {item.unit} ({item.period})"
    unit = {"usd_pair": " USD", "percent_pair": "%"}.get(CATALOG[key]["type"], "")
    if isinstance(item.value, dict):
        return " · ".join(f"{p} {item.value[p]}{unit}" if item.value[p] is not None
                          else f"{p} unspecified" for p in ("A", "B"))
    return item.value


def rows(sheet, other=None):
    for key, item in (sheet.terms | sheet.context).items():
        label = f"{key} · {CATALOG[key]['name']}" if key in CATALOG else CONTEXT[key][0]
        row = {"Field": label}
        for column, draft in [("Left" if other else "Value", sheet), ("Right", other)]:
            if draft:
                value = draft.terms[key] if key in CATALOG else draft.context[key]
                note = f" · {value.note}" if getattr(value, "note", "") else ""
                row[column] = f"{display(key, value)} · {value.status}{note}"
        if other:
            right = other.terms[key] if key in CATALOG else other.context[key]
            if item.status != "confirmed" or right.status != "confirmed":
                row["Comparison"] = "Unresolved"
            else:
                row["Comparison"] = "Same" if equivalent(key, item, right) else "Different"
        yield row


def equivalent(key, left, right):
    if key in CONTEXT:
        return left.unit == right.unit and Decimal(left.value) == Decimal(right.value)
    if left.note != right.note:
        return False
    if CATALOG[key]["type"].startswith("enum"):
        return left.value == right.value
    return all(Decimal(left.value[p]) == Decimal(right.value[p]) for p in ("A", "B"))

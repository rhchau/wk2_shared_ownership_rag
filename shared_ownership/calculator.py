"""Local, read-only USD illustrations for two participants."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext

from .sheets import CENT, CONTEXT, equivalent

EXPENSES = {"financing": "ACQ-02", "carrying": "TEN-02",
            "maintenance": "TEN-03", "usage": "TEN-05"}
SALE = ("sale_price", "selling_cost", "payoff")
LIMITS = (
    "Educational USD illustration. Acquisition costs are separate and unallocated. "
    "Use principal and interest without escrow and exclude HOA-covered services from other bills. "
    "Annual amounts assume 12 identical months. The sale uses the stated payoff and excludes taxes, "
    "other liens and closing adjustments. No forecast or shortfall split."
)


@dataclass(frozen=True)
class Result:
    label: str
    status: str
    total: Decimal | None = None
    a: Decimal | None = None
    b: Decimal | None = None
    formula: str = ""
    basis: tuple = ()


def cents(amount):
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def money(value):
    return "—" if value is None else f"{value:,.2f}"


def split(sheet, key, total):
    term = sheet.terms[key]
    if term.status != "confirmed":
        return None, None, f"Confirm {key} ({term.status})"
    a = cents(total * Decimal(term.value["A"]) / 100)
    return a, total - a, f"{key}: {term.value['A']}% / {term.value['B']}% of {money(total)}"


def calculate(sheet):
    sheet.validate()
    amounts = {k: Decimal(v.value) if v.status == "confirmed" else None
               for k, v in sheet.context.items()}
    with localcontext() as ctx:
        # Leave enough precision for products before rounding to cents.
        ctx.prec = max(40, 2 * max(len(str(v.value)) for v in
                                   (sheet.terms | sheet.context).values()) + 12)
        return {**acquisition(sheet, amounts), **tenure(sheet, amounts), **sale(sheet, amounts)}


def acquisition(sheet, amounts):
    term = sheet.terms["ACQ-01"]
    price, loan = amounts["purchase_price"], amounts["initial_loan"]
    a = b = capital = None
    if term.status == "confirmed":
        a, b = (cents(Decimal(term.value[p])) for p in ("A", "B"))
        capital = a + b
    funding = "Missing " + ", ".join(name for name, value in
              (("ACQ-01", capital), ("price", price), ("loan", loan)) if value is None)
    formula = f"A + B: {money(capital)} · Loan: {money(loan)} · Price: {money(price)}"
    if capital is not None and price is not None:
        if loan is not None:
            difference = capital + cents(loan) - cents(price)
            funding = "Reconciled" if not difference else f"Mismatch (funding − price): {money(difference)}"
        elif capital > cents(price):
            funding = f"Excess contributions: {money(capital - cents(price))}"
    costs = amounts["acquisition_costs"]
    return {
        "capital": Result("Capital contributions", "Confirmed" if capital is not None else "Missing ACQ-01",
                          capital, a, b, "ACQ-01 · A + B", ("purchase_price",)),
        "funding": Result("Purchase funding", funding,
                          capital + cents(loan) if capital is not None and loan is not None else None,
                          formula=formula, basis=("purchase_price",)),
        "acquisition_costs": Result("Acquisition costs", "Unallocated" if costs is not None else "Missing costs",
                                    cents(costs) if costs is not None else None, formula="Excluded from funding"),
    }


def tenure(sheet, amounts):
    results = {}
    for key, term in EXPENSES.items():
        label = CONTEXT[key][0]
        if amounts[key] is None:
            results[key] = Result(label, "Missing monthly amount", formula=term, basis=(key,))
            continue
        total = cents(amounts[key])
        a, b, detail = split(sheet, term, total)
        results[key] = Result(label, "Allocated" if a is not None else detail, total, a, b, detail, (key,))
    known = [r for r in results.values() if r.a is not None]
    status = "Complete" if len(known) == 4 else f"Partial · {len(known)}/4 allocated"
    a = sum(r.a for r in known) if known else None
    b = sum(r.b for r in known) if known else None
    label = "total" if len(known) == 4 else "subtotal"
    for key, period, factor in [("monthly", "Monthly", 1), ("annual", "Annual", 12)]:
        results[key] = Result(f"{period} {label}", status,
                              (a + b) * factor if known else None,
                              a * factor if known else None, b * factor if known else None,
                              f"Sum of allocated monthly categories × {factor}", tuple(EXPENSES))
    return results


def sale(sheet, amounts):
    price, cost, payoff = (amounts[k] for k in SALE)
    if None in (price, cost, payoff):
        missing = ", ".join(CONTEXT[k][0] for k in SALE if amounts[k] is None)
        return {"sale": Result("Net sale proceeds", f"Missing {missing}", basis=SALE)}
    percentage = sheet.context["selling_cost"].unit == "%"
    fee = cents(price * cost / 100 if percentage else cost)
    net = cents(price) - fee - cents(payoff)
    formula = f"Sale {money(price)} − cost {money(fee)}"
    if percentage:
        formula += f" ({cost}%)"
    formula += f" − payoff {money(payoff)}"
    if net < 0:
        result = Result("Sale deficit", "Unallocated deficit", net, formula=formula, basis=SALE)
    elif net == 0:
        result = Result("Net sale proceeds", "Break-even", net, net, net, formula, SALE)
    else:
        a, b, detail = split(sheet, "DIS-03", net)
        result = Result("Net sale proceeds", "Allocated" if a is not None else detail,
                        net, a, b, f"{formula} · {detail}", SALE)
    return {"sale": result}


def comparison(left, right):
    first, second = calculate(left), calculate(right)
    for key, x in first.items():
        y = second[key]
        differences = [CONTEXT[k][0] for k in x.basis
                       if left.context[k].status != "confirmed" or right.context[k].status != "confirmed"
                       or not equivalent(k, left.context[k], right.context[k])]
        allow = not differences and x.a is not None and y.a is not None
        if key in ("annual", "monthly"):
            allow = allow and x.status == y.status == "Complete"
        note = "Different or missing: " + ", ".join(differences) if differences else ""
        if not allow and not note:
            note = f"{x.status} / {y.status}"
        yield {"USD": x.label if x.label == y.label else f"{x.label} / {y.label}",
               "Left total": money(x.total), "Right total": money(y.total),
               "Left A": money(x.a), "Right A": money(y.a),
               "Left B": money(x.b), "Right B": money(y.b),
               "Δ A": money(y.a - x.a) if allow else "—",
               "Δ B": money(y.b - x.b) if allow else "—",
               "Basis": note or "Same assumptions"}

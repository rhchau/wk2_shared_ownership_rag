"""Two read-only, fictional classroom revisions. Never write them to the draft store."""

from .sheets import Assumption, CONTEXT, Sheet, Term

CEDAR = "ceda000167c4420e919c4802dbbfa101"
MAPLE = "abcd00029f0c403cb480c9a86b5b2002"
STAMP = "2026-12-17T00:00:00+00:00"


def examples():
    return [build(CEDAR), build(MAPLE)]


def build(identity):
    equal = identity == CEDAR
    name = "Cedar · Equal partners" if equal else "Maple · Unequal contributions"
    sheet = Sheet(name, sheet_id=identity, revision=1, created_at=STAMP, updated_at=STAMP,
                  demo_rates={"acquisition_costs": 75, "financing": 96, "carrying": 48,
                              "maintenance": 24, "usage": 36})

    def put(key, value, note):
        if isinstance(value, tuple):
            value = dict(zip(("A", "B"), value))
        sheet.set_term(key, Term(value, "confirmed", note))

    def split(key, a, note):
        share = 50 if equal else a
        put(key, (str(share), str(100 - share)), note)

    put("ACQ-01", ("75000", "75000") if equal else ("120000", "30000"),
        "Each owner puts this cash toward the purchase price. Acquisition costs are separate.")
    split("ACQ-02", 40, "This divides monthly principal and interest between the owners. Escrow is excluded.")
    split("ACQ-03", 70, "Equity records each owner's economic stake. The sale proceeds split is a separate choice.")
    put("TEN-01", ("full", "full") if equal else ("partial", "full"),
        "Both owners live here full time." if equal else "Alex stays on weekends. Blair lives here full time.")
    split("TEN-02", 70, "These shares cover recurring property bills such as taxes and insurance.")
    split("TEN-03", 60, "This divides routine upkeep and repairs, excluding work already covered by the HOA.")
    put("TEN-04", "joint approval" if equal else "individual B",
        "Both must agree before a remodel." if equal else "Blair can approve a remodel alone. Funding is a separate decision.")
    split("TEN-05", 20, "Utilities follow the owners' expected use of the home.")
    put("DIS-01", ("conditional", "conditional") if equal else ("conditional", "unrestricted"),
        "Each owner must offer their share to the other first." if equal else
        "Alex must offer the share to Blair first. This draft places no matching condition on Blair.")
    put("DIS-02", "joint sale" if equal else "explore buyout",
        "The owners plan to sell together if either wants to leave." if equal else
        "The owners will discuss one buying out the other. No price or purchase is guaranteed.")
    split("DIS-03", 60, "This divides positive cash left after selling costs and payoff. It does not allocate a deficit.")
    for key, amount in (("purchase_price", "600000"), ("sale_price", "700000"), ("payoff", "450000")):
        sheet.set_context(key, Assumption(CONTEXT[key][1], amount, "confirmed"))
    sheet.validate()
    return sheet

"""Opt-in OpenRouter checks using fictional replies and no saved drafts."""

from shared_ownership.extraction import extract
from shared_ownership.sheets import Term

CASES = [
    ("ACQ-01", "A is putting in a hundred grand.", {"A": "100000", "B": None}),
    ("ACQ-02", "A will shoulder the entire mortgage. B won't pay anything.", {"A": "100", "B": "0"}),
    ("ACQ-03", "We'll split ownership down the middle.", {"A": "50", "B": "50"}),
    ("TEN-01", "A will live here full time and B will never live here.", {"A": "full", "B": "none"}),
    ("TEN-02", "B covers the full bill for taxes and insurance.", {"A": "0", "B": "100"}),
    ("TEN-03", "We want repairs divided equally.", {"A": "50", "B": "50"}),
    ("TEN-04", "We both need to agree before renovating.", "joint approval"),
    ("TEN-05", "Let's give A seventy percent of utilities and B thirty percent.", {"A": "70", "B": "30"}),
    ("DIS-01", "A must seek consent to transfer. B has no restrictions.",
     {"A": "conditional", "B": "unrestricted"}),
    ("DIS-02", "Neither of us has decided how to exit.", "undecided"),
    ("DIS-03", "A gets sixty percent of net proceeds, B gets forty.", {"A": "60", "B": "40"}),
]


def main():
    failures = []
    for key, text, expected in CASES:
        term, question = extract(text, key)
        print(key, term, question, flush=True)
        if not term or term.value != expected or term.status != "proposed":
            failures.append(key)
    correction, _ = extract("Actually make it seventy for A and thirty for B.", "ACQ-02",
                            Term({"A": "50", "B": "50"}, "proposed"))
    print("Correction", correction)
    if not correction or correction.value != {"A": "70", "B": "30"}:
        failures.append("correction")
    term, question = extract("A should pay twice as much as B.", "ACQ-02")
    print("Ratio", term, question)
    if term or not question:
        failures.append("ratio")
    if failures:
        raise AssertionError(f"Failed cases: {failures}")


if __name__ == "__main__":
    main()

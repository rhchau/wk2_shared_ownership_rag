"""Score saved educational runs without making network calls."""

import json
from math import ceil
from statistics import mean, median

TARGETS = {"Faithfulness": 90, "Hit@5": 80, "Recall@5": None, "Coverage": 80,
           "Valid citations": 100, "Abstention": 100, "Clarification": 100}


def load_run(path, checked=True):
    run = json.loads(path.read_text(encoding="utf-8"))
    audit = path.parent.parent / "reviews" / path.name
    if not checked or not audit.exists():
        return run
    notes = json.loads(audit.read_text(encoding="utf-8"))
    if notes["run"] != run["started_utc"]:
        raise ValueError("Review belongs to a different run")
    run["verification"] = notes["verification"]
    run["method"] = notes["method"]
    for row in run["cases"]:
        if row["status"] == "answer" and row["review"]:
            claims = notes["claims"][row["id"]]
            if not claims or any(not set(c["support"]) <= set(row["evidence"]) for c in claims):
                raise ValueError("Review references missing evidence")
            row["review"]["claims"] = claims
    return run


def missing(row):
    return sorted(set(row["expected_card_ids"]) - set(row["ranked_ids"][:5]))


def behavior(row):
    return {"grounded_answer": "answer", "clarify": "clarify",
            "abstain": "abstain"}[row["expected_behavior"]] == row["status"]


def score(run):
    rows = run["cases"]
    answerable = [r for r in rows if r["expected_behavior"] == "grounded_answer"]
    answers = [r for r in rows if r["status"] == "answer"]
    reviews = [r["review"] for r in answers if r["review"]]
    claims = [c for review in reviews for c in review["claims"]]
    citations = [c for review in reviews for c in review["citations"]]
    complete = (run["phase"] == "finished" and len(rows) == run["expected_count"]
                and len(reviews) == len(answers) and all(r["status"] != "error" for r in rows))
    results = {}

    def add(name, count, total, ratio=None):
        percent = 100 * (ratio if ratio is not None else count / total) if total else None
        goal = TARGETS[name]
        status = ("Incomplete" if not complete or percent is None else
                  "Measured" if goal is None else "Met" if percent >= goal else "Missed")
        results[name] = {"percent": percent, "target": goal, "status": status,
                         "basis": f"{count}/{total}" if ratio is None else f"Mean of {total} questions"}

    add("Faithfulness", sum(bool(c["support"]) for c in claims), len(claims))
    recall = [(len(r["expected_card_ids"]) - len(missing(r))) / len(r["expected_card_ids"])
              for r in answerable]
    add("Hit@5", sum(value > 0 for value in recall), len(recall))
    add("Recall@5", 0, len(recall), mean(recall) if recall else None)
    add("Coverage", sum(map(behavior, answerable)), len(answerable))
    add("Valid citations", sum(c["valid"] for c in citations), len(citations))
    for name, expected in [("Abstention", "abstain"), ("Clarification", "clarify")]:
        group = [r for r in rows if r["expected_behavior"] == expected]
        add(name, sum(map(behavior, group)), len(group))
    times = sorted(r["latency_ms"] for r in rows if r["status"] != "error")
    return {"metrics": results, "complete": complete,
            "p50": median(times) if times else None,
            "p95": times[ceil(0.95 * len(times)) - 1] if times else None}


def issues(row):
    flags = []
    if not behavior(row):
        flags.append("Unexpected response")
    if missing(row):
        flags.append("Missing " + ", ".join(missing(row)))
    if row["status"] == "answer":
        if not row["review"]:
            flags.append("Awaiting review")
        else:
            if any(not c["support"] for c in row["review"]["claims"]):
                flags.append("Unsupported claim")
            if any(not c["valid"] for c in row["review"]["citations"]):
                flags.append("Citation issue")
    return flags


def percent(value):
    return "—" if value is None else f"{value:.1f}%"

import json
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from shared_ownership import chat, dashboard, evaluate, metrics, provider


def example():
    return {"id": "T01", "question": "What is the term?", "expected_key_points": ["point"],
            "expected_behavior": "grounded_answer", "expected_card_ids": ["KB-ACQ-01", "KB-ACQ-02"],
            "status": "answer", "answer": "A statement [KB-ACQ-01]", "latency_ms": 100,
            "ranked_ids": ["KB-ACQ-01"], "evidence": {"KB-ACQ-01": "Passage"},
            "review": {"claims": [{"statement": 1, "claim": "A", "support": ["KB-ACQ-01"], "reason": "Shown"},
                                  {"statement": 1, "claim": "B", "support": [], "reason": "Absent"}],
                       "citations": [{"statement": 1, "card_id": "KB-ACQ-01", "direct": True,
                                      "valid": True, "reason": "Shown"}]}}


def run(*rows):
    return {"generation": "test", "judge": "test", "index": {"model": "test"},
            "cases": list(rows), "phase": "finished", "expected_count": len(rows)}


def test_partial_multi_source_hit_and_coverage():
    first = example()
    second = dict(example(), review=None, status="abstain", ranked_ids=[], latency_ms=200)
    result = metrics.score(run(first, second))
    m = result["metrics"]
    assert m["Faithfulness"]["percent"] == 50
    assert m["Hit@5"]["percent"] == 50
    assert m["Recall@5"]["percent"] == 25
    assert m["Coverage"]["percent"] == 50
    assert m["Valid citations"]["percent"] == 100
    assert result["p50"] == 150 and result["p95"] == 200
    assert "Unsupported claim" in metrics.issues(first)


def test_no_claims_does_not_pass():
    result = metrics.score(run(dict(example(), status="abstain", review=None)))["metrics"]
    assert result["Faithfulness"]["percent"] is None
    assert result["Coverage"]["status"] == "Missed"


def test_wrong_answer_on_unsupported_included_in_claims():
    wrong = dict(example(), expected_behavior="abstain", expected_card_ids=[])
    correct = dict(wrong, status="abstain", review=None)
    result = metrics.score(run(wrong, correct))["metrics"]
    assert result["Abstention"]["percent"] == 50
    assert result["Faithfulness"]["basis"] == "1/2"
    assert result["Hit@5"]["percent"] is None


@pytest.mark.parametrize("status", ["answer", "error"])
def test_incomplete_run(status):
    data = metrics.score(run(dict(example(), status=status, review=None)))
    assert not data["complete"]
    assert all(item["status"] == "Incomplete" for item in data["metrics"].values())


def test_invalid_judge_outputs():
    row = example()
    row["review"]["claims"][0]["support"] = ["fake"]
    with pytest.raises(ValueError):
        evaluate.validate_review(row["review"], [row["answer"]], row["evidence"])
    row = example()
    row["review"]["citations"].clear()
    with pytest.raises(ValueError):
        evaluate.validate_review(row["review"], [row["answer"]], row["evidence"])


def test_direct_support_and_membership():
    row = example()
    row["review"]["citations"][0]["direct"] = False
    review = evaluate.validate_review(row["review"], [row["answer"]], row["evidence"])
    assert not review["citations"][0]["valid"]


def test_capture_isolated_and_sanitized():
    case = example()
    with patch.object(chat, "ask", side_effect=ValueError("secret")) as call:
        result = evaluate.run_case(case)
        assert call.call_args.args == (case["question"],)
        assert result["error"] == "ValueError" and "secret" not in str(result)


def test_dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    with patch.object(provider, "connect") as connect:
        app = AppTest.from_file(str(provider.ROOT / "app.py"), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Evaluation").run()
        assert app.info and not app.exception
        (tmp_path / "test.json").write_text(json.dumps(run(example())))
        app.run()
        assert not app.exception and app.metric[0].value == "50.0%"
        assert app.expander[0].label.startswith("1. KB-ACQ-01")
        app.checkbox[0].check().run()
        assert not app.exception and app.warning
        connect.assert_not_called()


def test_frozen_run_review_and_dashboard():
    path = evaluate.RUNS / "20261218T064805988527Z.json"
    raw = metrics.load_run(path, checked=False)
    checked = metrics.load_run(path)
    assert raw["phase"] == "finished" and len(raw["cases"]) == 18
    for row in checked["cases"]:
        if row["review"]:
            evaluate.validate_review(row["review"], row["answer"].split("\n\n"), row["evidence"])
            for claim in row["review"]["claims"]:
                if claim["support"]:
                    quotes = claim["reason"].removeprefix("Evidence: ").split(" + ")
                    for key, quote in zip(claim["support"], quotes, strict=True):
                        assert quote.strip("“”").lower() in row["evidence"][key].lower()
    result = metrics.score(checked)
    assert result["complete"]
    assert result["metrics"]["Faithfulness"]["basis"] == "94/100"
    assert result["metrics"]["Abstention"]["basis"] == "3/4"
    assert result["metrics"]["Valid citations"]["basis"] == "42/42"
    assert metrics.score(raw)["metrics"]["Faithfulness"]["basis"] == "30/30"
    with patch.object(provider, "connect") as connect:
        app = AppTest.from_file(str(provider.ROOT / "app.py"), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Evaluation").run()
        app.selectbox[0].set_value(path).run()
        assert not app.exception and app.metric[0].value == "94.0%"
        app.checkbox[1].check().run()
        assert len(app.selectbox[1].options) == 4
        app.checkbox[0].check().run()
        assert not app.exception and app.metric[0].value == "100.0%"
        connect.assert_not_called()

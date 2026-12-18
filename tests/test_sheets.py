import json
import subprocess
import sys
from dataclasses import asdict
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from shared_ownership import lookup, store
from shared_ownership.provider import ROOT
from shared_ownership.sheets import CATALOG, CONTEXT, Assumption, Sheet, Term, rows


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")


def pair(a="60", b="40", status="confirmed"):
    return Term({"A": a, "B": b}, status)


def test_catalog_and_complete_record():
    s = Sheet("Plan")
    assert len(CATALOG) == 11
    for k, d in CATALOG.items():
        assert d["kb_id"] == "KB-" + k
        if d["type"] == "enum":
            t = Term(d["allowed"][0], "confirmed")
        elif d["type"] == "enum_pair":
            t = pair(*d["allowed"][:2])
        else:
            t = pair()
        s.set_term(k, t)
    for k in ("purchase_price", "sale_price", "payoff"):
        s.set_context(k, Assumption(CONTEXT[k][1], "100.00", "confirmed"))
    assert store.save(s).terms == s.terms


@pytest.mark.parametrize("key,value", [
    ("TEN-99", pair()), ("ACQ-01", pair("-1", "0")),
    ("ACQ-03", pair("10", "80")), ("TEN-02", pair(None, "100")),
    ("TEN-03", pair("101", "0")), ("DIS-03", pair("NaN", "50")),
    ("ACQ-02", pair("99.999999999999999999999999999999999", "0")),
    ("TEN-01", pair("full", "other")), ("TEN-04", Term("deny", "confirmed")),
    ("DIS-02", Term("joint sale", "unanswered")), ("DIS-01", pair("full", "none")),
])
def test_invalid_edits_leave_term_unchanged(key, value):
    s = Sheet("Example")
    with pytest.raises(ValueError):
        s.set_term(key, value)
    assert s.terms.get(key, Term()) == Term()


@pytest.mark.parametrize("key,item", [
    ("purchase_price", Assumption("acquisition", "0", "confirmed")),
    ("selling_cost", Assumption("disposition", "110", "confirmed", "%")),
    ("payoff", Assumption("disposition", "-1", "confirmed")),
    ("usage", Assumption("annual", "12", "confirmed")),
    ("usage", Assumption("monthly", "12", "confirmed", "%")),
])
def test_context_validation(key, item):
    with pytest.raises(ValueError):
        Sheet("Test").set_context(key, item)


def test_partial_draft_exact_revision_and_clone():
    s = Sheet("../Plan A")
    s.set_term("ACQ-03", pair("60.00", None, "proposed"))
    s.set_term("TEN-01", Term(status="not_applicable"))
    s.set_context("financing", Assumption("monthly", "0", "confirmed"))
    s.set_context("selling_cost", Assumption("disposition", "6.20", "confirmed", "%"))
    first = store.save(s)
    assert "No confirmed value" in lookup.fact(first, "ACQ-03")
    assert "0 USD" in lookup.fact(first, "financing")
    assert first.context["usage"].value is None
    edit = store.load(first.sheet_id, 1)
    edit.set_term("ACQ-03", pair("60.00", "40"))
    second = store.save(edit)
    assert "60.00%" in lookup.fact(second, lookup.resolve("What is my equity split?"))
    assert "revision 2" in lookup.fact(second, "ACQ-03")
    assert second.terms["DIS-03"].value is None
    clone = second.clone("Plan B")
    clone.terms["ACQ-03"].value.update(A="25", B="75")
    other = store.save(clone)
    assert other.sheet_id != second.sheet_id and other.revision == 1
    assert store.load(first.sheet_id, 1) == first
    assert store.load(first.sheet_id, 2) == second
    assert store.load(other.sheet_id, 1) == other
    assert len(store.saved()) == 3
    with pytest.raises(ValueError, match="newer revision"):
        store.save(first)
    assert store.load(first.sheet_id, 2) == second
    with pytest.raises(ValueError):
        store.load("../foo", 1)


def test_comparison():
    a, b = Sheet("A"), Sheet("B")
    a.set_term("ACQ-03", pair())
    b.set_term("ACQ-03", pair("60.00", "40.0"))
    a.set_term("TEN-05", pair())
    b.set_term("TEN-05", pair("30", "70"))
    b.set_term("TEN-03", pair(status="proposed"))
    a.set_context("selling_cost", Assumption("disposition", "5", "confirmed", "%"))
    b.set_context("selling_cost", Assumption("disposition", "5", "confirmed"))
    values = {r["Field"].split(" · ")[0]: r for r in rows(a, b)}
    assert values["ACQ-03"]["Comparison"] == "Same"
    assert values["TEN-05"]["Comparison"] == "Different"
    assert values["TEN-03"]["Comparison"] == "Unresolved"
    assert "proposed" in values["TEN-03"]["Right"]
    assert values["Selling cost"]["Comparison"] == "Different"


def test_ambiguous_lookup():
    assert lookup.resolve("What are our monthly maintenance costs?") == "maintenance"
    assert lookup.resolve("What is the monthly maintenance split?") == "TEN-03"
    assert lookup.resolve("Which sale price did we use?") == "sale_price"
    for q in ["What is the split?", "equity and maintenance", "FOO-10"]:
        with pytest.raises(ValueError):
            lookup.resolve(q)


def test_failure_leaves_no_snapshot():
    with patch.object(store.os, "link", side_effect=OSError("write failure")):
        with pytest.raises(OSError):
            store.save(Sheet("Example"))
    assert not list(store.DIRECTORY.iterdir())


def test_corrupt_record():
    s = store.save(Sheet("Example"))
    data = asdict(s)
    data["terms"]["UNKNOWN"] = {}
    store.location(s.sheet_id, 1).write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Cannot read"):
        store.load(s.sheet_id, 1)


def button(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception, [e.message for e in app.exception]


def test_workspace():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=10).run()
    app.sidebar.radio[0].set_value("Structure & Create").run()
    app.text_input[0].set_value("Cedar")
    button(app, "Apply draft details")
    app.selectbox[0].set_value("ACQ-03").run()
    app.text_input[3].set_value("65")
    app.text_input[4].set_value("40")
    button(app, "Confirm term")
    assert app.error and app.session_state["draft"].terms["ACQ-03"].value is None
    app.text_input[4].set_value("35")
    button(app, "Confirm term")
    button(app, "Save revision")
    assert store.saved()[0].terms["ACQ-03"] == pair("65", "35")
    assert app.title[0].value == "Review & Analyze"
    app.chat_input[0].set_value("What is the equity split?").run()
    assert any("65%" in t.value for t in app.text)
    button(app, "Clone as new draft")
    button(app, "Save revision")
    assert len(store.saved()) == 2
    app.sidebar.radio[0].set_value("Compare").run()
    assert not app.exception and len(app.dataframe[0].value) == 21


def test_restart_in_another_process():
    store.save(Sheet("Cedar"))
    store.save(Sheet("Maple"))
    code = """
import sys
from pathlib import Path
from shared_ownership import store
store.DIRECTORY = Path(sys.argv[1])
print(sorted((s.name, s.revision) for s in store.saved()))
"""
    result = subprocess.run([sys.executable, "-c", code, str(store.DIRECTORY)],
                            cwd=ROOT, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[('Cedar', 1), ('Maple', 1)]"


def test_edit_revision_and_assumptions():
    original = store.save(Sheet("Cedar"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=10).run()
    app.sidebar.radio[0].set_value("Review & Analyze").run()
    button(app, "Open for editing")
    app.radio(key="phase").set_value("Tenure").run()
    app.selectbox[1].set_value("partial")
    app.selectbox[2].set_value("none")
    app.text_input[-1].set_value("Weekends")
    button(app, "Keep proposal")
    assert app.session_state["draft"].terms["TEN-01"].status == "proposed"
    button(app, "Confirm term")
    app.radio(key="phase").set_value("Assumptions").run()
    app.selectbox[0].set_value("sale_price").run()
    app.text_input[-1].set_value("700,000")
    button(app, "Confirm assumption")
    button(app, "Save revision")
    assert store.load(original.sheet_id, 1) == original
    updated = store.load(original.sheet_id, 2)
    assert updated.terms["TEN-01"] == Term({"A": "partial", "B": "none"}, "confirmed", "Weekends")
    assert updated.context["selling_cost"] == Assumption("disposition", "2", "confirmed", "%")
    assert app.selectbox[0].value == (original.sheet_id, 2)


def test_explain_uses_only_catalog():
    from shared_ownership.chat import Reply

    s = Sheet("This name is private")
    s.set_term("ACQ-01", Term({"A": "1", "B": "20"}, "confirmed", "Private note"))
    store.save(s)
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.sidebar.radio[0].set_value("Review & Analyze").run()
    with patch("shared_ownership.chat.ask", return_value=Reply("abstain", "No evidence", [], [])) as ask:
        button(app, "Explain this term")
    ask.assert_called_once_with("What does Capital contribution mean in this class model?")

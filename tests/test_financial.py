import json
from dataclasses import asdict
from decimal import Decimal as D
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from shared_ownership import calculator, export, guide, store
from shared_ownership.calculator import calculate, comparison
from shared_ownership.provider import ROOT
from shared_ownership.sheets import Assumption, CONTEXT, Sheet, Term


def amount(s, key, value, unit="USD"):
    s.set_context(key, Assumption(CONTEXT[key][1], value, "confirmed", unit))


def pair(a, b, status="confirmed"):
    return Term({"A": a, "B": b}, status)


@pytest.fixture
def sheet(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")
    s = Sheet("Cedar")
    s.set_term("ACQ-01", pair("120000", "30000"))
    amount(s, "purchase_price", "600000")
    with patch("shared_ownership.sheets.random.randint", return_value=60):
        amount(s, "sale_price", "700000")
    amount(s, "payoff", "450000")
    for term, split in zip(("ACQ-02", "TEN-02", "TEN-03", "TEN-05"),
                           [("60", "40"), ("50", "50"), ("0", "100"), ("80", "20")]):
        s.set_term(term, pair(*split))
    s.set_term("ACQ-03", pair("90", "10"))
    s.set_term("DIS-03", pair("60", "40"))
    return s


def test_acquisition(sheet):
    result = calculate(sheet)
    assert result["capital"].a == 120000 and result["capital"].b == 30000
    assert result["funding"].total == 600000 and result["funding"].status == "Reconciled"
    assert result["acquisition_costs"].total == 4200 and result["acquisition_costs"].a is None
    amount(sheet, "initial_loan", "449999")
    assert "Mismatch" in calculate(sheet)["funding"].status
    amount(sheet, "purchase_price", "100000")
    assert "Excess" in calculate(sheet)["funding"].status
    sheet.set_term("ACQ-01", pair("100", "100", "proposed"))
    assert calculate(sheet)["funding"].total is None


def test_tenure_is_independent(sheet):
    r = calculate(sheet)
    assert [r[k].a for k in calculator.EXPENSES] == [210, 175, 0, 280]
    assert [r[k].b for k in calculator.EXPENSES] == [140, 175, 350, 70]
    assert (r["monthly"].total, r["monthly"].a, r["monthly"].b) == (1400, 665, 735)
    assert (r["annual"].total, r["annual"].a, r["annual"].b) == (16800, 7980, 8820)


@pytest.mark.parametrize("key", list(calculator.EXPENSES))
def test_partial_and_invalid(sheet, key):
    k = calculator.EXPENSES[key]
    sheet.set_term(k, pair("20", "90", "proposed"))
    r = calculate(sheet)
    assert r[key].a is None and k in r[key].status
    assert r["monthly"].total == 1050 and "Partial" in r["annual"].status
    sheet.terms[k].status = "confirmed"
    with pytest.raises(ValueError):
        calculate(sheet)


def test_missing_and_zero_amounts():
    s = Sheet("Incomplete")
    assert calculate(s)["monthly"].total is None and calculate(s)["sale"].total is None
    s.set_term("TEN-05", pair("50", "50"))
    assert "Missing" in calculate(s)["usage"].status
    amount(s, "usage", "0")
    assert calculate(s)["usage"].a == 0
    s.context["usage"].value = "-1"
    with pytest.raises(ValueError):
        calculate(s)


def test_sale_and_unconfirmed_split(sheet):
    sale = calculate(sheet)["sale"]
    assert (sale.total, sale.a, sale.b) == (236000, 141600, 94400)
    sheet.set_term("DIS-03", Term())
    sale = calculate(sheet)["sale"]
    assert sale.total == 236000 and sale.a is None and "DIS-03" in sale.status
    amount(sheet, "payoff", "686000")
    assert calculate(sheet)["sale"].status == "Break-even"
    amount(sheet, "payoff", "686001")
    loss = calculate(sheet)["sale"]
    assert loss.total == -1 and loss.a is None and loss.b is None


@pytest.mark.parametrize("cost,unit", [("6", "%"), ("42000", "USD")])
def test_legacy_sale(sheet, cost, unit):
    sheet.demo_rates = {}
    amount(sheet, "selling_cost", cost, unit)
    sale = calculate(sheet)["sale"]
    assert (sale.total, sale.a, sale.b) == (208000, 124800, 83200)


def test_residual_cents():
    s = Sheet("Rounding")
    s.set_term("TEN-02", pair("50", "50"))
    amount(s, "carrying", "0.05")
    result = calculate(s)
    assert result["monthly"].a == D("0.03") and result["monthly"].b == D("0.02")
    assert result["annual"].b == D("0.24")
    amount(s, "sale_price", "0.25")
    amount(s, "payoff", "0.19")
    s.set_term("DIS-03", pair("50", "50"))
    sale = calculate(s)["sale"]
    assert (sale.total, sale.a, sale.b) == (D("0.05"), D("0.03"), D("0.02"))


def test_comparison(sheet):
    copy = sheet.clone("Maple")
    copy.set_term("ACQ-02", pair("50", "50"))
    copy.set_term("DIS-03", pair("50", "50"))
    rows = list(comparison(sheet, copy))
    assert rows[-3]["Δ A"] == "-35.00"
    assert rows[-2]["Δ B"] == "420.00"
    assert rows[-1]["Δ A"] == "-23,600.00"
    amount(copy, "payoff", "400000")
    sale = list(comparison(sheet, copy))[-1]
    assert sale["Δ A"] == "—" and "payoff" in sale["Basis"]
    copy.set_term("TEN-05", Term())
    assert list(comparison(sheet, copy))[-3]["Δ B"] == "—"
    amount(copy, "sale_price", "900000")
    assert "Different" in list(comparison(sheet, copy))[-3]["Basis"]


def test_exports_match_selected_revision(sheet):
    sheet.set_term("TEN-01", Term({"A": "full", "B": None}, "proposed", "Guest | <tag>\n# untrusted"))
    with pytest.raises(ValueError):
        export.downloads(sheet)
    original = store.save(sheet)
    edit = store.load(original.sheet_id, 1)
    edit.set_term("DIS-03", pair("50", "50"))
    revised = store.save(edit)
    md, raw = export.downloads(original)
    assert export.downloads(store.load(original.sheet_id, 1)) == (md, raw)
    record = json.loads(raw)
    assert record["sheet"] == asdict(original) and Sheet.from_record(record["sheet"]) == original
    assert record["term_units"]["ACQ-02"] == "%"
    assert record["illustrations_usd"]["sale"]["a"] == "141600.00"
    assert "Revision 1" in md and "141,600.00" in md and "proposed" in md and "monthly" in md
    assert r"Guest \| \<tag\>" in md and "<tag>" not in md
    assert "118,000.00" in export.downloads(revised)[0]


def test_category_questions_do_not_return_household_total(sheet):
    original = store.save(sheet)
    answer = guide.local_answer("What is maintenance per month?", original, "ACQ-01")
    assert "350.00" in answer and "1,400.00" not in answer
    assert "DIS-03" in guide.local_answer("Net sale proceeds percentages?", original, "ACQ-01")


def test_saved_ui_and_local_questions(sheet):
    original = store.save(sheet)
    other = store.save(sheet.clone("Other"))
    with patch("shared_ownership.provider.connect") as connect:
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Review & Analyze").run()
        app.selectbox[0].set_value((original.sheet_id, 1)).run()
        assert not app.exception and len(app.get("download_button")) == 2
        assert "141,600.00" in app.dataframe[0].value["A"].values
        app.chat_input[0].set_value("What are our net sale proceeds?").run()
        assert any("236,000.00" in t.value for t in app.text)
        app.sidebar.radio[0].set_value("Compare").run()
        assert not app.exception and "Δ A" in app.dataframe[1].value
        assert "16,800.00" in guide.local_answer("annual costs", original, "ACQ-01", other)
        connect.assert_not_called()

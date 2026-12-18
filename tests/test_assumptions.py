from dataclasses import asdict
from decimal import Decimal
import json
from unittest.mock import patch

import pytest

from shared_ownership import extraction, guide, store
from shared_ownership.sheets import (CONTEXT, DEMO_COSTS, INPUTS, Assumption, Sheet,
                                     Term, cost_summary, loan_details)
from tests.test_guide import start, send, click


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")


def enter(sheet, key, amount):
    sheet.set_context(key, Assumption(CONTEXT[key][1], amount, "confirmed"))


def test_walkthrough():
    app = start()
    with patch("shared_ownership.extraction.extract") as llm:
        send(app, "A will contribute 100K, and B will contribute 200K")
        send(app, "confirm")
        app.radio(key="phase").set_value("Assumptions").run()
        assert len(app.selectbox[0].options) == 3
        send(app, "Purchase price is $600,000")
        assert app.text_input[-1].value == "600,000"
        assert any("$300,000.00" in x.value for x in app.info)
        assert app.session_state["draft"].context["purchase_price"].value is None
        send(app, "confirm")
        assert app.selectbox[0].value == "sale_price"
        assert any("Initial loan: $300,000.00" in x.value for x in app.text)
        send(app, "700K")
        send(app, "confirm")
        assert app.selectbox[0].value == "payoff"
        send(app, "200000")
        send(app, "confirm")
        assert app.session_state["draft"].context["payoff"].value == "200000"
        assert not store.saved()
        click(app, "Save revision")
        assert store.saved()[0].context["initial_loan"].value == "300000.00"
        llm.assert_not_called()


def test_loan_follows_confirmed_capital_only():
    sheet = Sheet("Cedar")
    enter(sheet, "purchase_price", "100000")
    sheet.set_term("ACQ-01", Term({"A": "60000", "B": "20000"}, "proposed"))
    assert sheet.context["initial_loan"].value is None
    sheet.set_term("ACQ-01", Term({"A": "60000", "B": "20000"}, "confirmed"))
    assert sheet.context["initial_loan"].value == "20000.00"
    enter(sheet, "sale_price", "150000")
    enter(sheet, "purchase_price", "80000")
    assert sheet.context["initial_loan"].value == "0.00"
    assert sheet.context["financing"].value == "0.00"
    enter(sheet, "purchase_price", "70000")
    assert sheet.context["initial_loan"].value is None
    assert "exceed" in loan_details(sheet)[1]
    sheet.set_term("ACQ-01", Term())
    assert sheet.context["initial_loan"].value is None


@pytest.mark.parametrize("sale", ["0", "1.00", "130.78", "120000.01", "700000"])
def test_caps_at_maximum_rate(sale):
    s = Sheet("Maple")
    with patch("shared_ownership.sheets.random.randint", return_value=100):
        enter(s, "sale_price", sale)
    total = Decimal(sale) * Decimal("0.02")
    assert s.context["selling_cost"] == Assumption("disposition", "2", "confirmed", "%")
    for key in DEMO_COSTS:
        item = s.context[key]
        cost = Decimal(item.value) * (12 if item.period == "monthly" else 1)
        assert 0 <= cost <= Decimal(sale) / 100
        total += cost
    assert total <= Decimal(sale) / 10


def test_rates_persist_and_values_recalculate():
    s = Sheet("Maple")
    enter(s, "sale_price", "120000")
    first = store.save(s)
    assert set(first.demo_rates) == set(DEMO_COSTS)
    assert all(1 <= rate <= 100 for rate in first.demo_rates.values())
    edit = store.load(first.sheet_id, 1)
    enter(edit, "sale_price", "240000")
    assert edit.demo_rates == first.demo_rates == edit.clone("Copy").demo_rates
    assert Decimal(edit.context["usage"].value) == 2 * Decimal(first.context["usage"].value)
    edit.set_context("sale_price", Assumption("disposition"))
    assert all(edit.context[k].value is None for k in (*DEMO_COSTS, "selling_cost"))
    enter(edit, "sale_price", "120000")
    assert edit.context == first.context
    edit.demo_rates["carrying"] = 101
    with pytest.raises(ValueError):
        store.save(edit)
    assert store.load(first.sheet_id, 1) == first


def test_cost_summary_at_ceiling():
    sheet = Sheet("Demo")
    with patch("shared_ownership.sheets.random.randint", return_value=100):
        enter(sheet, "sale_price", "600000")
    summary = cost_summary(sheet)
    assert "$12,000.00" in summary and "$42,000.00" in summary and "7.00%" in summary


def test_legacy_snapshot_unchanged():
    old = asdict(Sheet("Old"))
    del old["demo_rates"]
    old["context"]["selling_cost"] = asdict(Assumption("disposition", "6", "confirmed", "%"))
    assert Sheet.from_record(old).context["selling_cost"].value == "6"


@pytest.mark.parametrize("key", INPUTS)
def test_structured_amount_and_validation(key):
    payload = {"term_id": key, "intent": "propose", "choice": "600000", "question": None}
    item, _ = extraction.interpret(json.dumps(payload), key, None)
    assert item.value == "600000" and item.status == "proposed"
    payload["choice"] = "-100"
    with pytest.raises(ValueError):
        extraction.interpret(json.dumps(payload), key, None)
    assert guide.proposal("600k", key).value == "600000"

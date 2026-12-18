from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from shared_ownership import chat, guide, store
from shared_ownership.provider import ROOT
from shared_ownership.sheets import CATALOG, Sheet, Term


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")


def start(page="Structure & Create"):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=10).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    return app


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def send(app, message):
    app.chat_input[0].set_value(message).run()
    assert not app.exception


def messages(app):
    return "\n".join(t.value for m in app.chat_message for t in m.text)


def test_guidance_for_every_field():
    sheet = Sheet("Maple")
    assert all(guide.prompt(k) for k in guide.FIELDS)
    assert set(guide.PROMPTS) == set(CATALOG)
    assert guide.next_field(sheet, "ACQ-03") == "TEN-01"
    assert guide.next_field(sheet, "DIS-03") == "purchase_price"
    assert guide.next_field(sheet, "payoff") == "ACQ-01"
    sheet.set_term("ACQ-02", Term(status="not_applicable"))
    assert guide.next_field(sheet, "ACQ-01") == "ACQ-03"


@pytest.mark.parametrize("question", ["B 500 and A 20", "A -1 and B 1", "A 1,23 and B 5",
                                      "A 1 and B 2?", "set A 50 and B 50", "60/40"])
def test_reject_unclear_or_wrong_unit(question):
    assert guide.proposal(question, "ACQ-01") is None


def test_numeric_preview_and_validation():
    assert guide.proposal("A 55.50% and B 44.50%", "TEN-02").value == {"A": "55.50", "B": "44.50"}
    assert guide.proposal("50/50", "TEN-01") is None
    with pytest.raises(ValueError, match="100"):
        guide.proposal("60/60", "ACQ-03")


def test_preview_all_choice_types():
    assert guide.proposal("joint approval", "TEN-04") == Term("joint approval", "proposed")
    assert guide.proposal("explore buyout", "DIS-02").status == "proposed"
    assert guide.proposal("A: full, B: partial", "TEN-01").value == {"A": "full", "B": "partial"}
    assert guide.proposal("A unrestricted and B conditional", "DIS-01").value["B"] == "conditional"
    assert guide.proposal("A: none, B: unknown", "TEN-01") is None
    assert guide.proposal("individual A or joint approval", "TEN-04") is None


def test_draft_history_survives_navigation_and_explanation():
    app = start()
    send(app, "A 20 and B 30")
    click(app, "Keep chat proposal unconfirmed")
    with patch("shared_ownership.chat.ask", return_value=chat.Reply("answer", "Reference text", [], [])) as ask:
        send(app, "Explain this term")
        ask.assert_called_once_with("What does Capital contribution mean in this class model?")
    assert app.session_state["draft"].terms["ACQ-01"].status == "proposed"
    click(app, "Confirm term")
    send(app, "What’s next?")
    assert app.selectbox[0].value == "ACQ-02"
    assert "Reference text" in messages(app)
    assert "A 20 and B 30" in messages(app)


def test_conversation_to_confirmed_form():
    app = start()
    with patch("shared_ownership.chat.ask") as ask:
        send(app, "A will contribute $120,000 and B will contribute $30,000.")
        assert app.session_state["draft"].terms["ACQ-01"].status == "unanswered"
        click(app, "Keep chat proposal unconfirmed")
        assert app.session_state["draft"].terms["ACQ-01"].status == "proposed"
        assert app.text_input[3].value == "120,000"
        click(app, "Confirm term")
        assert app.session_state["draft"].terms["ACQ-01"].status == "confirmed"
        click(app, "Next unanswered")
        assert app.selectbox[0].value == "ACQ-02"
        send(app, "60/40")
        click(app, "Discard proposal")
        assert app.session_state["draft"].terms["ACQ-02"].status == "unanswered"
        send(app, "next")
        assert app.selectbox[0].value == "ACQ-03"
        send(app, "next")
        assert app.radio(key="phase").value == "Tenure"
        assert app.selectbox[0].value == "TEN-01"
        send(app, "What's missing?")
        assert "ACQ-02" in messages(app)
        assert not store.saved()
        ask.assert_not_called()


def test_preview_never_moves_to_another_field():
    app = start()
    send(app, "A 800 and B 150")
    app.selectbox[0].set_value("ACQ-03").run()
    assert "Keep chat proposal unconfirmed" not in [b.label for b in app.button]
    send(app, "50/80")
    assert app.error
    assert app.session_state["draft"].terms["ACQ-03"].value is None


def test_thousands_are_currency_only():
    first = guide.proposal("A $100k", "ACQ-01")
    assert guide.proposal("2.5005 K", "ACQ-01", first).value == {"A": "100000", "B": "2500.5"}
    assert guide.proposal("A 10K, and B 90K", "ACQ-03") is None
    with pytest.raises(ValueError):
        guide.dollars("10,00K")


@pytest.mark.parametrize("text,key", [
    ("B pays everything", "ACQ-02"),
    ("Owner B will cover all the carrying costs.", "TEN-02"),
    ("B pays 100% of maintenance", "TEN-03"),
    ("B will pay for all utilities", "TEN-05"),
])
def test_full_payment_by_b(text, key):
    assert guide.proposal(text, key) == Term({"A": "0", "B": "100"}, "proposed")


@pytest.mark.parametrize("text,key", [
    ("A will pay for all expenses", "ACQ-03"),
    ("A will pay for all expenses", "DIS-03"),
    ("A will pay for all expenses", "ACQ-01"),
    ("A will pay for all utilities", "ACQ-02"),
    ("A will pay for all expenses except insurance", "ACQ-02"),
    ("Will A pay for all expenses?", "ACQ-02"),
    ("A will pay for most expenses", "ACQ-02"),
])
def test_do_not_infer_full_payment(text, key):
    assert guide.proposal(text, key) is None


def test_all_expenses_fills_only_active_financing_term():
    app = start()
    send(app, "A will contribute 100K, and B will contribute 200K")
    send(app, "confirm")
    assert app.selectbox[0].value == "ACQ-02"
    with patch("shared_ownership.chat.ask") as ask:
        send(app, "A will pay for all expenses")
        assert [w.value for w in app.text_input[3:5]] == ["100", "0"]
        assert app.session_state["draft"].terms["ACQ-02"].status == "unanswered"
        send(app, "confirm")
        ask.assert_not_called()
    sheet = app.session_state["draft"]
    assert sheet.terms["ACQ-02"] == Term({"A": "100", "B": "0"}, "confirmed")
    assert app.selectbox[0].value == "ACQ-03"
    assert all(sheet.terms[k].value is None for k in ("ACQ-03", "TEN-02", "TEN-03", "TEN-05", "DIS-03"))


def test_chat_thousands_autofill_and_confirm():
    app = start()
    send(app, "A will contribute 100K, and B will contribute 200K")
    assert [w.value for w in app.text_input[3:5]] == ["100,000", "200,000"]
    assert app.session_state["draft"].terms["ACQ-01"].status == "unanswered"
    click(app, "Confirm term")
    expected = Term({"A": "100000", "B": "200000"}, "confirmed")
    assert app.session_state["draft"].terms["ACQ-01"] == expected
    send(app, "A $1.5k and B 2K")
    assert [w.value for w in app.text_input[3:5]] == ["1,500", "2,000"]
    click(app, "Discard proposal")
    assert app.session_state["draft"].terms["ACQ-01"] == expected
    assert [w.value for w in app.text_input[3:5]] == ["100,000", "200,000"]
    assert not store.saved()


def test_progressive_chat_and_optional_note():
    app = start()
    with patch("shared_ownership.chat.ask") as ask:
        send(app, "A will contribute $120,000")
        assert "B’s contribution" in app.info[-1].value
        send(app, "confirm")
        assert app.error and app.selectbox[0].value == "ACQ-01"
        send(app, "$30,000")
        assert "add a note" in app.info[-1].value
        send(app, "Note: Excludes acquisition costs")
        assert "Financing responsibility" in app.info[-1].value
        assert app.session_state["draft"].terms["ACQ-01"].status == "unanswered"
        send(app, "confirm")
        assert app.selectbox[0].value == "ACQ-02"
        assert app.session_state["draft"].terms["ACQ-01"] == Term(
            {"A": "120000", "B": "30000"}, "confirmed", "Excludes acquisition costs")
        send(app, "B 40%")
        assert "A’s percentage" in app.info[-1].value
        send(app, "70%")
        assert app.error and "100" in app.error[0].value
        send(app, "60%")
        send(app, "skip")
        assert "Equity interest" in app.info[-1].value
        click(app, "Confirm and continue to ACQ-03 · Equity interest")
        assert app.selectbox[0].value == "ACQ-03"
        assert app.session_state["draft"].terms["ACQ-02"].value == {"B": "40", "A": "60"}
        assert not store.saved()
        ask.assert_not_called()


def test_complete_all_eleven_terms_from_chat():
    app = start()
    replies = ["A 120000 and B 30000", "50/50", "60/40", "A full and B partial",
               "60/40", "50/50", "joint approval", "70/30",
               "A unrestricted and B conditional", "joint sale", "65/35"]
    for key, answer in zip(CATALOG, replies, strict=True):
        assert app.selectbox[0].value == key
        send(app, answer)
        assert "All required values" in app.info[-1].value
        assert "Next unanswered" not in [button.label for button in app.button]
        send(app, "confirm")
        assert app.session_state["draft"].terms[key].status == "confirmed"
    assert app.selectbox[0].value == "purchase_price"
    assert not store.saved()


def test_guided_lifecycle_and_conditions():
    app = start()
    app.selectbox[0].set_value("ACQ-03").run()
    send(app, "55/45")
    click(app, "Skip optional note")
    send(app, "confirm")
    assert app.radio(key="phase").value == "Tenure"
    send(app, "A: full")
    assert "B’s choice" in app.info[-1].value
    send(app, "partial")
    assert "timing or access" in app.info[-1].value
    send(app, "Note: B on weekends")
    send(app, "confirm")
    assert app.session_state["draft"].terms["TEN-01"].note == "B on weekends"
    app.selectbox[0].set_value("TEN-05").run()
    send(app, "50/50")
    send(app, "confirm")
    assert app.radio(key="phase").value == "Disposition"
    send(app, "A: conditional, B: unrestricted")
    assert "transfer conditions" in app.info[-1].value
    send(app, "Condition: Discuss with B first")
    send(app, "confirm")
    assert app.session_state["draft"].terms["DIS-01"].note == "Discuss with B first"
    send(app, "joint sale")
    send(app, "confirm")
    send(app, "60/40")
    send(app, "confirm")
    assert app.radio(key="phase").value == "Assumptions"
    assert app.selectbox[0].value == "purchase_price"


def test_mid_preview_explanation_preserves_input():
    app = start()
    send(app, "A 0")
    with patch("shared_ownership.chat.ask", return_value=chat.Reply("answer", "Example", [], [])):
        click(app, "Explain this term")
    send(app, "B 150")
    send(app, "next")
    assert app.session_state["draft"].terms["ACQ-01"].status == "unanswered"
    assert "Financing responsibility" in app.info[-1].value
    send(app, "confirm")
    assert app.session_state["draft"].terms["ACQ-01"].value == {"A": "0", "B": "150"}


def test_reference_question_and_recovery():
    app = start()
    app.checkbox(key="guide_reference").check().run()
    with patch("shared_ownership.chat.ask", return_value=chat.Reply("answer", "Educational only", [], [])) as ask:
        send(app, "What does this mean?")
        ask.assert_called_once_with("What does this mean?", guide.field_name("ACQ-01"))
    assert "Educational only" in messages(app)
    with patch("shared_ownership.chat.ask", side_effect=ValueError("Missing index")):
        send(app, "What about B?")
        assert "Missing index" in app.error[0].value
    app.checkbox(key="guide_reference").uncheck().run()
    send(app, "What is this?")
    assert "unanswered" in messages(app)


def test_review_and_compare_are_read_only_and_isolated():
    a = Sheet("Oak")
    a.set_term("ACQ-03", Term({"A": "60", "B": "40"}, "confirmed"))
    one = store.save(a)
    one.set_term("ACQ-03", Term({"A": "70", "B": "30"}, "confirmed"))
    two = store.save(one)
    b = store.save(a.clone("Beech"))
    app = start("Review & Analyze")
    with patch("shared_ownership.chat.ask") as ask:
        app.selectbox[0].set_value((two.sheet_id, 2)).run()
        send(app, "What is our equity split?")
        assert "70%" in messages(app) and "revision 2" in messages(app)
        app.selectbox[0].set_value((two.sheet_id, 1)).run()
        assert not messages(app)
        send(app, "What is our equity split?")
        assert "60%" in messages(app) and "70%" not in messages(app)
        app.sidebar.radio[0].set_value("Compare").run()
        send(app, "Compare equity")
        assert "Oak" in messages(app) and "Beech" in messages(app)
        send(app, "What's different?")
        assert "Different confirmed fields" in messages(app)
        click(app, "Clear chat")
        assert not messages(app)
        ask.assert_not_called()
    assert store.load(b.sheet_id, 1) == b
    assert store.load(two.sheet_id, 2) == two

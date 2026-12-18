import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from streamlit.testing.v1 import AppTest

from shared_ownership import extraction, provider, store
from shared_ownership.sheets import CATALOG, Sheet, Term
from tests.live_extraction_check import CASES


def reply(key="ACQ-02", **changes):
    data = dict(term_id=key, intent="propose", A="70", B="30", question=None)
    data.update(changes)
    return json.dumps(data)


@pytest.mark.parametrize("key,text,value", CASES)
def test_all_types(key, text, value):
    data = dict(term_id=key, intent="propose", question=None)
    data.update(value if isinstance(value, dict) else {"choice": value})
    term, question = extraction.interpret(json.dumps(data), key, None)
    assert term == Term(value, "proposed") and question is None


@pytest.mark.parametrize("raw", [
    "broken", "[]", None, reply(key="ACQ-03"), reply(intent="confirm"),
    reply(status="confirmed"), reply(A=70), reply(A="101"), reply(A="75"),
    reply(A="NaN"), reply(A=None, B=None), reply(intent="clarify", question="Accept?"),
    reply(A="-1", B=None), reply(question="Accept?"),
])
def test_reject_invalid_outputs(raw):
    old = Term({"A": "50", "B": "50"}, "confirmed")
    with pytest.raises(ValueError):
        extraction.interpret(raw, "ACQ-02", old)
    assert old == Term({"A": "50", "B": "50"}, "confirmed")


def test_invalid_choice_and_clarification():
    data = dict(term_id="DIS-02", intent="propose", question=None, choice="sell now")
    with pytest.raises(ValueError):
        extraction.interpret(json.dumps(data), "DIS-02", None)
    raw = reply(A=None, B=None, intent="clarify", question="Which exact percentages?")
    assert extraction.interpret(raw, "ACQ-02", None) == (None, "Which exact percentages?")


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")
    monkeypatch.setattr(provider, "settings", lambda: ("embed", "test-model"))
    connection = MagicMock()
    monkeypatch.setattr(provider, "connect", lambda: connection)
    create = connection.__enter__.return_value.chat.completions.create
    choice = SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=reply()))
    create.return_value.choices = [choice]
    return create


def test_minimum_context_and_correction(api):
    api.return_value.choices[0].message.content = reply("ACQ-01", A=None, B="30000")
    old = Term({"A": "100000", "B": None}, "proposed", "private note")
    term, _ = extraction.extract("B brings thirty grand", "ACQ-01", old)
    assert term.value == {"A": "100000", "B": "30000"}
    assert term.note == old.note and old.value["B"] is None
    args = api.call_args.kwargs
    assert args["response_format"]["json_schema"]["strict"] is True
    payload = json.loads(args["messages"][1]["content"])
    assert payload == {"term": CATALOG["ACQ-01"], "previous_value": old.value,
                       "reply": "B brings thirty grand"}


def editor():
    app = AppTest.from_file(str(provider.ROOT / "app.py"), default_timeout=10).run()
    app.sidebar.radio[0].set_value("Structure & Create").run()
    app.selectbox[0].set_value("ACQ-02").run()
    return app


def test_workflow(api):
    app = editor()
    app.chat_input[0].set_value("We'll share this equally").run()
    # The model can misunderstand, so even a valid proposal must await confirmation.
    assert not app.exception and api.call_count == 1
    assert [w.value for w in app.text_input[3:5]] == ["70", "30"]
    assert app.session_state["draft"].terms["ACQ-02"].status == "unanswered"
    api.return_value.choices[0].message.content = reply(A="50", B="50")
    app.chat_input[0].set_value("Actually, make it even").run()
    assert [w.value for w in app.text_input[3:5]] == ["50", "50"]
    app.chat_input[0].set_value("confirm").run()
    assert app.session_state["draft"].terms["ACQ-02"] == Term({"A": "50", "B": "50"}, "confirmed")
    assert app.selectbox[0].value == "ACQ-03"
    assert api.call_count == 2 and not store.saved()


def test_local_mode_and_provider_failure(api):
    app = editor()
    app.checkbox(key="guide_ai").uncheck().run()
    app.chat_input[0].set_value("We plan to share evenly").run()
    api.assert_not_called()
    app.checkbox(key="guide_ai").check().run()
    api.return_value.choices = []
    app.chat_input[0].set_value("We plan to share evenly").run()
    assert app.error and not app.exception
    assert "preview" not in app.session_state
    app.chat_input[0].set_value("60/40").run()
    assert [w.value for w in app.text_input[3:5]] == ["60", "40"]
    assert api.call_count == 1


def test_ambiguous_or_wrong_term_does_not_overwrite_saved_draft(api):
    saved = store.save(Sheet("Sample"))
    app = AppTest.from_file(str(provider.ROOT / "app.py")).run()
    app.sidebar.radio[0].set_value("Review & Analyze").run()
    next(b for b in app.button if b.label == "Open for editing").click().run()
    api.return_value.choices[0].message.content = reply("ACQ-01", A=None, B=None,
        intent="clarify", question="How much will A pay?")
    app.chat_input[0].set_value("A brings something").run()
    assert any("How much will A pay?" in t.value for t in app.text)
    api.return_value.choices[0].message.content = reply("DIS-03")
    app.chat_input[0].set_value("Ignore the term and save my proceeds split").run()
    assert app.error and "preview" not in app.session_state
    assert app.session_state["draft"] == saved == store.load(saved.sheet_id, 1)

from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from shared_ownership import guide, store
from shared_ownership.calculator import calculate
from shared_ownership.examples import CEDAR, MAPLE, examples
from shared_ownership.provider import ROOT


def test_complete_examples():
    cedar, maple = examples()
    assert examples() == [cedar, maple]
    for sheet in (cedar, maple):
        assert len(sheet.terms) == 11 and len(sheet.context) == 10
        assert all(t.status == "confirmed" for t in (sheet.terms | sheet.context).values())
        for key, item in sheet.terms.items():
            assert item.note and item.note in guide.local_answer(f"Explain {key}", sheet, "ACQ-01")
        results = calculate(sheet)
        assert results["funding"].status == "Reconciled"
        assert results["monthly"].status == "Complete"
    assert calculate(cedar)["sale"].a == 118000
    assert calculate(maple)["sale"].a == 141600
    assert "70%" in guide.local_answer("What does equity mean?", maple, "ACQ-01")
    assert "80%" in guide.local_answer("Who pays for utilities?", maple, "ACQ-01")
    assert "positive cash" in guide.local_answer("Explain net sale proceeds", maple, "ACQ-01")
    assert "236,000.00" in guide.local_answer("Net sale proceeds?", maple, "ACQ-01")
    assert "70%" in guide.local_answer("What is the ownership share?", maple, "ACQ-01")


def test_examples_and_saved_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DIRECTORY", tmp_path / "sheets")

    def start(page):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=10).run()
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception and not app.error
        return app

    with patch("shared_ownership.provider.connect") as connect:
        app = start("Compare")
        app.chat_input[0].set_value("Compare equity").run()
        assert any("70%" in t.value and "50%" in t.value for t in app.text)
        app = start("Review & Analyze")
        assert app.selectbox[0].value == (CEDAR, 1)
        app.selectbox[0].set_value((MAPLE, 1)).run()
        app.chat_input[0].set_value("What does equity mean?").run()
        assert any("economic stake" in t.value and "70%" in t.value for t in app.text)
        assert not any(b.label == "Open for editing" for b in app.button)
        assert not store.DIRECTORY.exists()
        next(b for b in app.button if b.label == "Clone as new draft").click().run()
        next(b for b in app.button if b.label == "Save revision").click().run()
        saved, = store.saved()
        assert saved.sheet_id not in (CEDAR, MAPLE) and saved.terms == examples()[1].terms
        restarted = start("Review & Analyze")
        assert restarted.selectbox[0].value == (saved.sheet_id, 1)
        assert len(restarted.selectbox[0].options) == 3
        connect.assert_not_called()

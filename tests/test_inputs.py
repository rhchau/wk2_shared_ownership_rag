"""Check the staged MVP inputs without building an index or calling a model."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "data/sample_corpus"
MANIFEST = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
CARDS = MANIFEST["documents"]


def test_card_inventory():
    catalog = (ROOT / "docs/TERM_UNIT_CATALOG.md").read_text(encoding="utf-8")
    terms = re.findall(r"^\| ([A-Z]{3}-\d{2}) \|", catalog, re.M)
    assert len(CARDS) == len(set(terms)) == 11
    assert {c["source_id"] for c in CARDS} == {"KB-" + term for term in terms}
    paths = {c["local_path"] for c in CARDS}
    assert len(paths) == 11
    assert paths | {"manifest.json"} == {
        p.relative_to(CORPUS).as_posix() for p in CORPUS.rglob("*") if p.is_file()
    }


def test_card_metadata_and_links():
    sources = {s["source_id"]: s["url"] for s in MANIFEST["sources"]}
    assert len(sources) == len(MANIFEST["sources"])
    for card in CARDS:
        path = (CORPUS / card["local_path"]).resolve()
        assert path.is_relative_to(CORPUS) and path.suffix == ".md"
        body = path.read_text(encoding="utf-8")
        term = card["source_id"].removeprefix("KB-")
        assert card["term_keys"] == [term]
        assert body.startswith("# " + card["title"] + "\n")
        assert "**Document ID:** " + card["source_id"] in body
        assert "**Term-unit ID:** " + term in body
        assert "**Lifecycle:** " + card["lifecycle"] in body
        assert "## Limitations" in body and "## References" in body
        assert card["reference_ids"]
        for ref in card["reference_ids"]:
            assert sources[ref].startswith("https://")
            assert any(line.startswith(f"- {ref}:") and f"({sources[ref]})" in line
                       for line in body.splitlines())


def test_evaluation_labels():
    lines = (ROOT / "evals/golden_questions.jsonl").read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines]
    assert len(cases) == len({case["id"] for case in cases}) == 18
    ids = {card["source_id"] for card in CARDS}
    for case in cases:
        assert set(case["expected_card_ids"]) <= ids
        assert bool(case["expected_card_ids"]) == (case["expected_behavior"] == "grounded_answer")

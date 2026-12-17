import json
import shutil
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from shared_ownership import index, provider
from shared_ownership.corpus import CORPUS, load_corpus


@pytest.fixture
def local(tmp_path, monkeypatch):
    root = shutil.copytree(CORPUS, tmp_path / "corpus")
    monkeypatch.setattr(provider, "settings", lambda: ("test-model", "unused"))
    # First card points in the query direction. Remaining cards tie at right angles.
    embed = MagicMock(side_effect=lambda texts, model: [[2, 0]] + [[0, 3]] * (len(texts) - 1))
    monkeypatch.setattr(provider, "embed", embed)
    return {"root": root, "path": tmp_path / "cards.npz"}


def test_clean_cards():
    docs, _ = load_corpus()
    assert len({doc.id for doc in docs}) == 11
    for doc in docs:
        assert "## Limitations" in doc.page_content
        assert "## Illustrative example" in doc.page_content
        assert "https://" not in doc.page_content
        assert doc.metadata["reference_urls"]
        assert doc.id == f"KB-{doc.metadata['term_id']}-01"


@pytest.mark.parametrize("fault", [
    "duplicate_id", "duplicate_path", "escape", "empty", "broken_json",
    "extra", "missing", "url", "lifecycle", "reference", "no_limits",
])
def test_reject_bad_corpus_before_embedding(local, fault):
    root = local["root"]
    manifest = root / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    first, second = data["documents"][:2]
    path = root / first["local_path"]
    match fault:
        case "duplicate_id":
            first["source_id"] = second["source_id"]
        case "duplicate_path":
            first["local_path"] = second["local_path"]
        case "escape":
            first["local_path"] = "../private.md"
        case "empty":
            path.write_text("  ")
        case "extra":
            (root / "private.txt").write_text("exclude")
        case "missing":
            path.unlink()
        case "url":
            data["sources"][0]["url"] = "http://example.org"
        case "lifecycle":
            first["lifecycle"] = "tenure"
        case "reference":
            first["reference_ids"] = ["UNKNOWN"]
        case "no_limits":
            path.write_text(path.read_text(encoding="utf-8").replace("## Limitations", ""),
                            encoding="utf-8")
    manifest.write_text("{" if fault == "broken_json" else json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        index.build(**local)
    provider.embed.assert_not_called()


def test_reuse_reopen_and_rank(local):
    status, config, shape = index.build(**local)
    assert status == "Built" and shape == (11, 2)
    assert index.build(**local) == ("Reused", config, shape)
    provider.embed.assert_called_once()
    hits = index.retrieve("purchase funding", **local)
    assert len(hits) == 5
    assert hits[0][0].metadata["card_id"] == "KB-ACQ-01"
    assert [score for _, score in hits] == [1, 0, 0, 0, 0]
    assert index.build(force=True, **local)[0] == "Built"


@pytest.mark.parametrize("change", ["card", "model", "manifest"])
def test_invalidate_and_rebuild(local, monkeypatch, change):
    _, old, _ = index.build(**local)
    if change == "model":
        monkeypatch.setattr(provider, "settings", lambda: ("other-model", "unused"))
    elif change == "card":
        path = local["root"] / "acquisition/capital_contribution.md"
        with path.open("a", encoding="utf-8") as stream:
            stream.write(" Additional example.")
    else:
        with (local["root"] / "manifest.json").open("a") as stream:
            stream.write("\n")
    with pytest.raises(ValueError, match="Stale"):
        index.retrieve("test", **local)
    provider.embed.assert_called_once()
    status, new, shape = index.build(**local)
    assert status == "Built" and shape == (11, 2)
    assert new["fingerprint"] != old["fingerprint"]


def test_missing_and_corrupt(local):
    with pytest.raises(ValueError, match="Missing index"):
        index.retrieve("test", **local)
    local["path"].write_bytes(b"bad")
    with pytest.raises(ValueError, match="Invalid index"):
        index.retrieve("test", **local)
    provider.embed.assert_not_called()
    assert index.build(**local)[0] == "Built"


def test_failed_rebuild_preserves_previous_index(local):
    index.build(**local)
    previous = local["path"].read_bytes()
    provider.embed.side_effect = ValueError("provider unavailable")
    with pytest.raises(ValueError, match="unavailable"):
        index.build(force=True, **local)
    assert local["path"].read_bytes() == previous


@pytest.mark.parametrize("rows", [[], [[0, 0]], [[float("nan"), 1]], [[1, 2, 3]]])
def test_bad_query_vectors(local, rows):
    index.build(**local)
    provider.embed.side_effect = lambda texts, model: rows
    with pytest.raises(ValueError, match="[Ee]mbedding"):
        index.retrieve("test", **local)


def test_embedding_response_order(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(provider, "connect", lambda: client)
    response = client.__enter__.return_value.embeddings.create.return_value
    response.data = [SimpleNamespace(index=1, embedding=[2]), SimpleNamespace(index=0, embedding=[1])]
    assert provider.embed(["a", "b"], "model") == [[1], [2]]
    response.data[0].index = 0
    with pytest.raises(ValueError, match="duplicate"):
        provider.embed(["a", "b"], "model")

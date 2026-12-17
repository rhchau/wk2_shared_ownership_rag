"""Build or search the local full-card cosine index."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

import numpy as np

from . import provider
from .corpus import CORPUS, load_corpus

INDEX = provider.ROOT / "runtime/index/cards.npz"
BUILD = "uv run --locked python -m shared_ownership.index build"


def normalized(rows, count):
    try:
        vectors = np.asarray(rows, dtype=np.float64)
    except (ValueError, TypeError):
        raise ValueError("Invalid embedding dimensions.") from None
    if vectors.ndim != 2 or len(vectors) != count or not vectors.shape[1]:
        raise ValueError("Invalid embedding count or dimensions.")
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.isfinite(lengths).all() or (lengths == 0).any():
        raise ValueError("Invalid embedding values.")
    return vectors / lengths


def snapshot(root, model):
    docs, digest = load_corpus(root)
    config = {"corpus": digest, "model": model, "endpoint": provider.BASE_URL,
              "chunking": "full-card-v1", "metric": "cosine",
              "ids": [doc.id for doc in docs]}
    signature = hashlib.sha256(json.dumps(config, sort_keys=True).encode())
    for doc in docs:
        signature.update(doc.page_content.encode())
    config["fingerprint"] = signature.hexdigest()
    return docs, config


def read_vectors(path, config):
    if not path.exists():
        raise ValueError(f"Missing index. Run {BUILD}")
    try:
        with np.load(path, allow_pickle=False) as saved:
            actual = json.loads(saved["config"].item())
            vectors = normalized(saved["vectors"], len(config["ids"]))
    except (OSError, KeyError, BadZipFile, EOFError, TypeError, ValueError):
        raise ValueError(f"Invalid index. Run {BUILD} --force") from None
    if actual != config:
        raise ValueError(f"Stale index. Run {BUILD}")
    return vectors


def build(*, force=False, root=CORPUS, path=INDEX):
    model, _ = provider.settings()
    docs, config = snapshot(root, model)
    if not force and path.exists():
        try:
            vectors = read_vectors(path, config)
        except ValueError:
            pass  # Replace a stale or damaged index only after a successful embedding.
        else:
            return "Reused", config, vectors.shape
    rows = provider.embed([doc.page_content for doc in docs], model)
    vectors = normalized(rows, len(docs))
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        pending = Path(temp.name)
    try:
        with pending.open("wb") as output:
            np.savez(output, vectors=vectors, config=json.dumps(config), allow_pickle=False)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    return "Built", config, vectors.shape


def retrieve(question, *, root=CORPUS, path=INDEX):
    """Return up to five (LangChain Document, cosine similarity) pairs."""
    if not question.strip():
        raise ValueError("Enter a nonempty question.")
    model, _ = provider.settings()
    docs, config = snapshot(root, model)
    vectors = read_vectors(path, config)
    query = normalized(provider.embed([question.strip()], model), 1)[0]
    if len(query) != vectors.shape[1]:
        raise ValueError(f"Embedding dimensions changed. Run {BUILD} --force")
    scores = vectors @ query
    return [(docs[i], float(scores[i])) for i in np.argsort(-scores, kind="stable")[:5]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build").add_argument("--force", action="store_true")
    commands.add_parser("search").add_argument("question")
    args = parser.parse_args()
    try:
        if args.command == "build":
            status, config, (count, size) = build(force=args.force)
            print(f"{status} {count} chunks x {size} dimensions, {config['model']}")
            print(config["fingerprint"])
        else:
            for doc, score in retrieve(args.question):
                print(f"{score:.4f}  {doc.metadata['card_id']}  {doc.metadata['title']}")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

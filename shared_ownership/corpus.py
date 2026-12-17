"""Validate the approved short-card format before any text leaves the machine."""

import hashlib
import json
import re
from urllib.parse import urlsplit

from langchain_core.documents import Document

from .provider import ROOT

CORPUS = ROOT / "data/sample_corpus"
HEADINGS = ["Definition and purpose", "Configuration and related terms",
            "Illustrative example", "Limitations", "References"]
DOMAINS = {"www.consumerfinance.gov", "consumer.ftc.gov", "www.law.cornell.edu",
           "myhome.freddiemac.com"}


def read_card(path, card, sources):
    text = path.read_text(encoding="utf-8-sig")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n", "\n", text.strip())
    text = re.sub(r"\n{3,}", "\n\n", text)
    card_id = card["source_id"]
    term = card_id.removeprefix("KB-")
    title = card["title"]
    lifecycle = card["lifecycle"]
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    header = parts[0].splitlines()
    if (not title.strip() or card["term_keys"] != [term] or card["format"] != "md"
            or not text.startswith(f"# {title}\n") or "\x00" in text
            or f"**Document ID:** {card_id}" not in header
            or f"**Term-unit ID:** {term}" not in header
            or f"**Lifecycle:** {lifecycle}" not in header
            or parts[1::2] != HEADINGS or not all(p.strip() for p in parts[2::2])):
        raise ValueError(f"Empty, incomplete or mismatched card: {card_id}")

    refs = card["reference_ids"]
    links = re.findall(r"^- ([\w-]+): \[.*?\]\((https://[^)]+)\)", parts[-1], re.M)
    if (not refs or len(set(refs)) != len(refs)
            or links != [(ref, sources[ref]) for ref in refs]
            or re.findall(r"https?://[^\s)]+", text) != [url for _, url in links]):
        raise ValueError(f"Reference mismatch: {card_id}")

    # Keep the teaching sections together. URLs and document fields travel as metadata.
    note = parts[-1].strip().split("\n\n")[-1]
    content = f"# {title}\n\n## " + text.split("\n## ", 1)[1].split("\n## References")[0].strip()
    if note and not note.startswith("- "):
        content += "\n\n" + note
    return Document(id=f"{card_id}-01", page_content=content, metadata={
        "card_id": card_id, "term_id": term, "title": title, "lifecycle": lifecycle,
        "section": "Full card", "reference_urls": [url for _, url in links],
        "source": card["local_path"],
    })


def load_corpus(root=CORPUS):
    catalog = (ROOT / "docs/TERM_UNIT_CATALOG.md").read_text(encoding="utf-8")
    expected = {f"KB-{term}": phase.lower() for term, phase in
                re.findall(r"^\| ([A-Z]{3}-\d{2}) \| (\w+) \|", catalog, re.M)}
    manifest = root / "manifest.json"
    files = set()
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Linked corpus inputs are not allowed.")
        if path.is_file() and path != manifest:
            files.add(path.relative_to(root).as_posix())
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        sources = {s["source_id"]: s["url"] for s in data["sources"]}
        if len(sources) != len(data["sources"]):
            raise ValueError("Duplicate source IDs.")
        for url in sources.values():
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.netloc not in DOMAINS or not parsed.path:
                raise ValueError("Unexpected source URL.")
        cards = data["documents"]
        if (len(cards) != 11 or len(expected) != 11
                or {c["source_id"]: c["lifecycle"] for c in cards} != expected):
            raise ValueError("Duplicate, missing or unexpected card IDs or lifecycle.")
        paths = {c["local_path"] for c in cards}
        if (len(paths) != 11 or paths != files or any(not re.fullmatch(
                c["lifecycle"] + r"/[a-z_]+\.md", c["local_path"]) for c in cards)):
            raise ValueError("Missing, duplicate or unexpected corpus paths.")
        docs = [read_card(root / c["local_path"], c, sources) for c in cards]
    except (KeyError, AttributeError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid manifest or missing reference metadata.") from exc
    digest = hashlib.sha256(manifest.read_bytes())
    for doc in docs:
        digest.update((root / doc.metadata["source"]).read_bytes())
    return docs, digest.hexdigest()

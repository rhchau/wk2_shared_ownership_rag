"""One immutable local JSON file per saved revision."""

import json
import os
import re
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import NamedTemporaryFile

from .provider import ROOT
from .sheets import Sheet, now

DIRECTORY = ROOT / "runtime/sheets"


def location(sheet_id, revision):
    if (not re.fullmatch("[a-f0-9]{32}", sheet_id) or type(revision) is not int
            or revision < 1):
        raise ValueError("Invalid sheet or revision.")
    return DIRECTORY / f"{sheet_id}.{revision}.json"


def load(sheet_id, revision):
    path = location(sheet_id, revision)
    try:
        sheet = Sheet.from_record(json.loads(path.read_text(encoding="utf-8")))
        if (sheet.sheet_id, sheet.revision) != (sheet_id, revision):
            raise ValueError("Mismatched revision.")
        return sheet
    except (AttributeError, KeyError, ValueError, TypeError, OSError) as exc:
        raise ValueError(f"Cannot read draft revision {path.name}.") from exc


def saved():
    records = []
    for path in DIRECTORY.glob("*.json"):
        match = re.fullmatch(r"([a-f0-9]{32})\.([1-9][0-9]*)\.json", path.name)
        if match:
            records.append(load(match[1], int(match[2])))
    return sorted(records, key=lambda sheet: sheet.updated_at, reverse=True)


def save(draft):
    draft.validate()
    if draft.revision:
        load(draft.sheet_id, draft.revision)
    snapshot = replace(draft, revision=draft.revision + 1, updated_at=now())
    path = location(snapshot.sheet_id, snapshot.revision)
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    data = json.dumps(asdict(snapshot), ensure_ascii=False, indent=2, allow_nan=False)
    # Publish a complete file atomically, without replacing an existing revision.
    with NamedTemporaryFile(dir=DIRECTORY, delete=False) as temp:
        pending = Path(temp.name)
    try:
        pending.write_text(data, encoding="utf-8")
        os.link(pending, path)
    except FileExistsError:
        raise ValueError("A newer revision exists. Open the latest revision or clone this draft.") from None
    finally:
        pending.unlink(missing_ok=True)
    return load(snapshot.sheet_id, snapshot.revision)

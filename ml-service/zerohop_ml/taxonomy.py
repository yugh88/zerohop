"""Loads the shared taxonomy (contracts/taxonomy.json) - the same file the Java service reads."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


def _taxonomy_path() -> Path:
    env = os.environ.get("ZEROHOP_TAXONOMY")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "contracts" / "taxonomy.json"
        if cand.exists():
            return cand
    bundled = here.parent / "taxonomy.json"  # copied in by the Dockerfile
    return bundled


@dataclass(frozen=True)
class Intent:
    key: str
    label: str
    category: str
    team: str
    privileged: bool
    pilot: bool
    question: str


_RAW = json.loads(_taxonomy_path().read_text())

INTENTS: dict[str, Intent] = {
    i["key"]: Intent(i["key"], i["label"], i["category"], i["team"], i["privileged"], i["pilot"], i["question"]) for i in _RAW["intents"]
}
INTENT_KEYS: list[str] = list(INTENTS)
PILOT_CATEGORIES: tuple[str, ...] = tuple(_RAW["pilotCategories"])
LEGACY_ROUTING: dict[str, str] = {c["key"]: c["legacyTeam"] for c in _RAW["categories"]}
CATEGORIES: dict[str, str] = {c["key"]: c["label"] for c in _RAW["categories"]}

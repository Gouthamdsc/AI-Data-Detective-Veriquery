"""Load gold questions, the dev/held-out split and expected answers (owner: Manideep)."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
GOLD_DIR = ROOT / "eval" / "gold"
SPLIT_FILE = GOLD_DIR / "split.json"
EXPECTED_FILE = GOLD_DIR / "expected.json"


def load_gold(gold_dir: Path = GOLD_DIR) -> list[dict]:
    qs: list[dict] = []
    for f in sorted(Path(gold_dir).glob("q*.yaml")):
        qs.extend(yaml.safe_load(f.read_text()) or [])
    ids = [q["id"] for q in qs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate gold question ids")
    return qs


def load_split(path: Path = SPLIT_FILE) -> dict:
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} not found - run scripts/make_split.py first")
    return json.loads(Path(path).read_text())


def select(questions: list[dict], split: dict, which: str) -> list[dict]:
    """which = 'dev' | 'heldout' | 'all'."""
    if which == "all":
        return questions
    wanted = set(split[which])
    return [q for q in questions if q["id"] in wanted]


def load_expected(path: Path = EXPECTED_FILE) -> dict:
    return json.loads(Path(path).read_text()) if Path(path).exists() else {}

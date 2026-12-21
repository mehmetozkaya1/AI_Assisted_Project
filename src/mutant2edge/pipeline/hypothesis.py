"""The edge-case hypothesis step (C2/C3): parse and check the model's JSON answer."""

from __future__ import annotations

import json
import re

VERDICTS = ("killable", "likely_equivalent")
CATEGORIES = ("boundary", "empty", "null_none", "negative", "zero", "large", "exception", "type", "other")
FIELDS = ("verdict", "edge_case_category", "distinguishing_input", "expected_original", "expected_mutant", "reasoning")
JSON_BLOCK = re.compile(r"```(?:json)?[ \t]*\n(.*?)```", re.DOTALL)


def parse_hypothesis(text: str) -> dict:
    """Return the hypothesis as a dict of strings; raise ValueError if the answer is unusable."""
    m = JSON_BLOCK.search(text)
    raw = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"answer is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("answer is not a JSON object")
    missing = [f for f in FIELDS if f not in data]
    if missing:
        raise ValueError(f"missing fields: {', '.join(missing)}")
    h = {f: "" if data[f] is None else str(data[f]).strip() for f in FIELDS}
    if h["verdict"] not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}, got {h['verdict']!r}")
    if h["edge_case_category"] not in CATEGORIES:
        h["edge_case_category"] = "other"
    return h
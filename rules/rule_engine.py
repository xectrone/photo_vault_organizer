"""Ordered category matching: the first matching enabled category wins."""
from __future__ import annotations

import re
from pathlib import Path

from models.domain import Category


def classify(path: Path, categories: list[Category]) -> str:
    name = path.name.casefold()
    for category in categories:
        if category.is_default:
            continue
        if not category.enabled:
            continue
        if any(_matches(name, rule.kind, rule.value) for rule in category.rules):
            return category.name
    default = next((c for c in categories if c.is_default), None)
    return default.name if default else "Camera"


def _matches(name: str, kind: str, value: str) -> bool:
    needle = value.casefold()
    if kind == "contains":
        return needle in name
    if kind == "starts_with":
        return name.startswith(needle)
    if kind == "ends_with":
        return name.endswith(needle)
    if kind == "regex":
        try:
            return re.search(value, name, re.IGNORECASE) is not None
        except re.error:
            return False
    return False

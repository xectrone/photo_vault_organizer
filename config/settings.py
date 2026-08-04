"""JSON backed settings with safe defaults and no registry dependencies."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from models.domain import Category, Rule

APP_DIR = Path(__file__).resolve().parents[1]
SETTINGS_PATH = APP_DIR / "config" / "settings.json"

DEFAULTS: dict[str, Any] = {
    "threshold": 25,
    "image_extensions": ["jpg", "jpeg", "png", "webp", "gif", "bmp", "heic", "tiff"],
    "video_extensions": ["mp4", "mov", "avi", "mkv", "3gp", "m4v", "webm"],
    "categories": [
        {"name": "Images", "enabled": True, "rules": [{"kind": "contains", "value": "-WA"}], "is_default": False},
        {"name": "Screenshots", "enabled": True, "rules": [{"kind": "starts_with", "value": "Screenshot"}, {"kind": "contains", "value": "Screen Shot"}], "is_default": False},
        {"name": "Camera", "enabled": True, "rules": [], "is_default": True},
    ],
}


class SettingsStore:
    def __init__(self, path: Path = SETTINGS_PATH) -> None:
        self.path = path
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")
            return json.loads(json.dumps(DEFAULTS))
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            return {**json.loads(json.dumps(DEFAULTS)), **loaded}
        except (OSError, json.JSONDecodeError):
            return json.loads(json.dumps(DEFAULTS))

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")

    def categories(self) -> list[Category]:
        return [Category(name=x["name"], enabled=x.get("enabled", True), rules=[Rule(**rule) for rule in x.get("rules", [])], is_default=x.get("is_default", False)) for x in self.data["categories"]]

    def set_categories(self, categories: list[Category]) -> None:
        self.data["categories"] = [asdict(category) for category in categories]
        self.save()

    def extensions(self) -> dict[str, set[str]]:
        return {"image": {f".{x.lower().lstrip('.')}" for x in self.data["image_extensions"]}, "video": {f".{x.lower().lstrip('.')}" for x in self.data["video_extensions"]}}

    def set_extensions(self, images: str, videos: str) -> None:
        self.data["image_extensions"] = _parse_extensions(images)
        self.data["video_extensions"] = _parse_extensions(videos)
        self.save()


def _parse_extensions(value: str) -> list[str]:
    return sorted({x.lower().lstrip(".") for x in value.replace(",", " ").split() if x.strip()})

"""Domain records shared by the analysis pipeline and user interface."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class Rule:
    kind: str
    value: str


@dataclass
class Category:
    name: str
    enabled: bool = True
    rules: list[Rule] = field(default_factory=list)
    is_default: bool = False


@dataclass
class MediaFile:
    path: Path
    media_type: str
    date_taken: datetime | None
    date_source: str
    category: str = "Camera"
    destination: Path | None = None
    duplicate_rename: bool = False


@dataclass
class MoveOperation:
    source: Path
    destination: Path
    category: str
    date_source: str


@dataclass
class AnalysisResult:
    root: Path
    files: list[MediaFile]
    moves: list[MoveOperation]
    folders_scanned: int = 0
    excluded_folders: list[Path] = field(default_factory=list)
    cancelled: bool = False

    def statistics(self) -> dict[str, Any]:
        categories: dict[str, int] = {}
        years: set[int] = set()
        unknown_dates = 0
        for media in self.files:
            categories[media.category] = categories.get(media.category, 0) + 1
            if media.date_taken:
                years.add(media.date_taken.year)
            else:
                unknown_dates += 1
        return {
            "total": len(self.files),
            "photos": sum(f.media_type == "image" for f in self.files),
            "videos": sum(f.media_type == "video" for f in self.files),
            "folders": self.folders_scanned,
            "years": sorted(years),
            "categories": categories,
            "unknown_dates": unknown_dates,
            "duplicates": sum(f.duplicate_rename for f in self.files),
            "day_folders": len({m.destination.parent for m in self.moves if m.destination.parent.name.count("-") == 1}),
        }


def serialize_move(move: MoveOperation) -> dict[str, str]:
    return {"source": str(move.source), "destination": str(move.destination), "category": move.category, "date_source": move.date_source}


def serialize_category(category: Category) -> dict[str, Any]:
    result = asdict(category)
    return result

"""Create a deterministic, collision-safe move plan without touching files."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from models.domain import MediaFile, MoveOperation


def build_plan(root: Path, files: list[MediaFile], threshold: int) -> list[MoveOperation]:
    camera_per_day = Counter(
        (f.date_taken.year, f.date_taken.month, f.date_taken.day)
        for f in files if f.category == "Camera" and f.date_taken
    )
    planned: set[Path] = set()
    moves: list[MoveOperation] = []
    for media in files:
        date = media.date_taken
        year = str(date.year) if date else "Unknown Date"
        destination_dir = root / year
        if media.category != "Camera":
            destination_dir /= media.category
        elif date and camera_per_day[(date.year, date.month, date.day)] > threshold:
            destination_dir /= f"{date.month:02d}-{date.day:02d}"
        destination = _unique_destination(destination_dir / media.path.name, planned, media.path)
        media.destination = destination
        media.duplicate_rename = destination.name != media.path.name
        planned.add(destination)
        if media.path.resolve() != destination.resolve():
            moves.append(MoveOperation(media.path, destination, media.category, media.date_source))
    return moves


def _unique_destination(candidate: Path, planned: set[Path], source: Path) -> Path:
    """Choose a unique name, without treating the source file itself as a collision."""
    result = candidate
    index = 1
    while result in planned or (result.exists() and result.resolve() != source.resolve()):
        result = candidate.with_name(f"{candidate.stem} ({index}){candidate.suffix}")
        index += 1
    return result

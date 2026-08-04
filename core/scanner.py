"""Read-only recursive media scanner with cancellation and progress callbacks."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

ProgressCallback = Callable[[int, str], None]


def scan_media(root: Path, excluded: list[Path], extensions: dict[str, set[str]], cancelled: Callable[[], bool], progress: ProgressCallback | None = None) -> tuple[list[tuple[Path, str]], int]:
    found: list[tuple[Path, str]] = []
    folders = 0
    excluded_resolved = {p.resolve() for p in excluded}
    for directory, subdirs, names in __import__("os").walk(root):
        current = Path(directory)
        if current.resolve() in excluded_resolved:
            subdirs[:] = []
            continue
        folders += 1
        if progress:
            progress(len(found), str(current))
        for name in names:
            if cancelled():
                return found, folders
            path = current / name
            suffix = path.suffix.casefold()
            if suffix in extensions["image"]:
                found.append((path, "image"))
            elif suffix in extensions["video"]:
                found.append((path, "video"))
    return found, folders

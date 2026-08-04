"""Explicit move execution and safe undo using the generated move log."""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from models.domain import MoveOperation, serialize_move


def execute(moves: list[MoveOperation], progress=None, cleanup_root: Path | None = None, protected_folders: list[Path] | None = None) -> dict:
    completed: list[MoveOperation] = []
    errors: list[dict[str, str]] = []
    start = datetime.now()
    for index, move in enumerate(moves, start=1):
        try:
            move.destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(move.source), str(move.destination))
            completed.append(move)
        except OSError as exc:
            errors.append({"source": str(move.source), "destination": str(move.destination), "error": str(exc)})
        if progress:
            progress(index, len(moves), move.source.name)
    removed_folders = remove_empty_folders(cleanup_root, protected_folders or []) if cleanup_root else []
    return {"created_at": start.isoformat(), "duration_seconds": round((datetime.now() - start).total_seconds(), 2), "moves": [serialize_move(m) for m in completed], "errors": errors, "empty_folders_removed": [str(path) for path in removed_folders]}


def remove_empty_folders(root: Path, protected_folders: list[Path]) -> list[Path]:
    """Remove empty source subfolders after organization, without touching protected folders."""
    try:
        resolved_root = root.resolve()
        protected = [folder.resolve() for folder in protected_folders]
    except OSError:
        return []
    removed: list[Path] = []
    # Work from the deepest path upward. Repeat to cover parents which become
    # empty only after a nested directory was removed during the prior pass.
    while True:
        removed_this_pass = 0
        try:
            directories = [Path(path) for path, _, _ in os.walk(resolved_root, topdown=False)]
        except OSError:
            break
        for directory in directories:
            if directory == resolved_root or any(directory == protected_folder or protected_folder in directory.parents for protected_folder in protected):
                continue
            try:
                directory.rmdir()
                removed.append(directory)
                removed_this_pass += 1
            except OSError:
                # A folder with files, a protected child, or an active file is kept.
                continue
        if not removed_this_pass:
            break
    return removed


def undo(log_path: Path) -> tuple[int, list[str]]:
    payload = json.loads(log_path.read_text(encoding="utf-8"))
    restored = 0
    errors: list[str] = []
    for move in reversed(payload.get("moves", [])):
        source, destination = Path(move["source"]), Path(move["destination"])
        try:
            if destination.exists() and not source.exists():
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(source))
                restored += 1
        except OSError as exc:
            errors.append(f"{destination}: {exc}")
    return restored, errors

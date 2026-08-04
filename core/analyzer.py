"""Coordinates scanning, date extraction, category matching, and planning."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from config.settings import SettingsStore
from core.metadata import detect_date
from core.planner import build_plan
from core.scanner import scan_media
from models.domain import AnalysisResult, MediaFile
from rules.rule_engine import classify


def analyze(root: Path, excluded: list[Path], store: SettingsStore, cancelled: Callable[[], bool] = lambda: False, progress: Callable[[int, str], None] | None = None) -> AnalysisResult:
    entries, folders = scan_media(root, excluded, store.extensions(), cancelled, progress)
    categories = store.categories()
    media: list[MediaFile] = []
    for index, (path, media_type) in enumerate(entries, start=1):
        if cancelled():
            return AnalysisResult(root, media, [], folders, excluded, True)
        date, source = detect_date(path)
        media.append(MediaFile(path, media_type, date, source, classify(path, categories)))
        if progress and index % 25 == 0:
            progress(index, path.name)
    return AnalysisResult(root, media, build_plan(root, media, int(store.data["threshold"])), folders, excluded)

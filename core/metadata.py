"""Date extraction, preferring EXIF then common filename dates then filesystem timestamps."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path


def detect_date(path: Path) -> tuple[datetime | None, str]:
    exif_date = _from_exif(path)
    if exif_date:
        return exif_date, "EXIF date taken"
    filename_date = _from_filename(path.name)
    if filename_date:
        return filename_date, "Filename"
    try:
        return datetime.fromtimestamp(path.stat().st_ctime), "File created date"
    except OSError:
        try:
            return datetime.fromtimestamp(path.stat().st_mtime), "File modified date"
        except OSError:
            return None, "Unknown"


def _from_exif(path: Path) -> datetime | None:
    try:
        from PIL import Image
        with Image.open(path) as image:
            exif = image.getexif()
            raw = exif.get(36867) or exif.get(306)
            if raw:
                return datetime.strptime(str(raw)[:19], "%Y:%m:%d %H:%M:%S")
    except (ImportError, OSError, ValueError, SyntaxError):
        pass
    return None


def _from_filename(name: str) -> datetime | None:
    patterns = [r"(?<!\d)(20\d{2})[-_.]?(0[1-9]|1[0-2])[-_.]?([0-2]\d|3[01])(?!\d)", r"(?<!\d)(\d{4})(\d{2})(\d{2})(?!\d)"]
    for pattern in patterns:
        match = re.search(pattern, name)
        if match:
            try:
                return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            except ValueError:
                continue
    return None

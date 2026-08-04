"""Portable JSON and HTML run reports."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path

from models.domain import AnalysisResult


def write_reports(result: AnalysisResult, execution: dict, reports_dir: Path) -> tuple[Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {"root": str(result.root), "statistics": result.statistics(), "execution": execution}
    json_path = reports_dir / f"organization_report_{stamp}.json"
    html_path = reports_dir / f"organization_report_{stamp}.html"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    stats = payload["statistics"]
    rows = "".join(f"<tr><th>{html.escape(str(k).replace('_', ' ').title())}</th><td>{html.escape(str(v))}</td></tr>" for k, v in stats.items())
    html_path.write_text(f"<html><head><title>Photo Vault Organizer Report</title><style>body{{font:16px Segoe UI;margin:40px;color:#1f2937}}table{{border-collapse:collapse}}th,td{{padding:9px 14px;border:1px solid #d1d5db;text-align:left}}th{{background:#f3f4f6}}</style></head><body><h1>Organization Completed</h1><p>Root: {html.escape(str(result.root))}</p><table>{rows}</table><h2>Execution</h2><p>Organized: {len(execution['moves'])} &middot; Errors: {len(execution['errors'])} &middot; Empty folders removed: {len(execution.get('empty_folders_removed', []))} &middot; Duration: {execution['duration_seconds']} seconds</p></body></html>", encoding="utf-8")
    return json_path, html_path

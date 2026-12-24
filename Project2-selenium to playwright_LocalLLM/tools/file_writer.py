"""Output File & Report Writer for converted Playwright Python scripts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def sanitize_filename(source_filename: str) -> str:
    """Sanitize logical filename and derive the Playwright output .py filename."""
    base = Path(source_filename or "test_selenium.py").name
    clean = re.sub(r"[^A-Za-z0-9_.-]", "_", base)
    if not clean or clean in {".", ".."}:
        clean = "test_selenium.py"
    stem = Path(clean).stem
    if stem.endswith("_playwright") or stem.endswith("_pw"):
        return f"{stem}.py"
    return f"{stem}_playwright.py"


def resolve_output_dir(output_dir: str) -> Path:
    """Resolve relative paths against project root and ensure directory exists."""
    raw = Path(output_dir.strip() or "./converted_tests")
    target = raw if raw.is_absolute() else (PROJECT_ROOT / raw)
    target = target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def write_conversion_deliverables(
    output_dir: str,
    source_filename: str,
    result_payload: dict[str, Any],
) -> tuple[str | None, str | None]:
    """Write converted .py file and JSON conversion report to target directory."""
    target_dir = resolve_output_dir(output_dir)
    py_filename = sanitize_filename(source_filename)
    stem = Path(py_filename).stem

    py_path = target_dir / py_filename
    report_path = target_dir / f"{stem}_report.json"

    converted_code = result_payload.get("converted_code", "")
    if converted_code.strip():
        py_path.write_text(converted_code.rstrip() + "\n", encoding="utf-8")
        result_payload["output_file_path"] = str(py_path)
    else:
        result_payload["output_file_path"] = None

    result_payload["report_file_path"] = str(report_path)
    report_path.write_text(json.dumps(result_payload, indent=2), encoding="utf-8")

    return result_payload["output_file_path"], result_payload["report_file_path"]

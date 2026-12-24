"""Layer 2/3 Pipeline Orchestrator: AST Analysis -> Ollama Conversion -> Validation/Repair -> File Delivery."""

from __future__ import annotations

import uuid
from typing import Any

import jsonschema

from tools.ast_analyzer import analyze_source
from tools.file_writer import write_conversion_deliverables
from tools.ollama_converter import convert_with_ollama, get_ollama_settings, repair_with_ollama
from tools.playwright_validator import extract_todo_items, needs_repair, validate_playwright_code

CONVERSION_REQUEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["source_code", "target_api", "target_framework", "output_dir"],
    "properties": {
        "source_code": {"type": "string", "minLength": 1},
        "source_filename": {"type": "string"},
        "target_api": {"type": "string", "enum": ["sync", "async"]},
        "target_framework": {"type": "string", "enum": ["pytest-playwright", "standalone"]},
        "output_dir": {"type": "string", "minLength": 1},
        "model": {"type": "string"},
        "options": {
            "type": "object",
            "properties": {
                "preserve_comments": {"type": "boolean"},
                "use_web_first_assertions": {"type": "boolean"},
                "strict_no_hallucination": {"type": "boolean"},
            },
        },
    },
}


def _merge_manual_items(
    llm_items: list[dict[str, Any]], todo_items: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Combine LLM-reported unsupported items and code TODO comments without duplicates."""
    merged: list[dict[str, Any]] = []
    seen: set[tuple[int | None, str]] = set()
    for item in [*llm_items, *todo_items]:
        if not isinstance(item, dict):
            continue
        line = item.get("line")
        reason = str(item.get("reason", "")).strip()
        key = (line if isinstance(line, int) else None, reason)
        if key not in seen and reason:
            seen.add(key)
            merged.append(
                {
                    "line": key[0],
                    "pattern": str(item.get("pattern", "Complex Pattern")),
                    "reason": reason,
                    "suggestion": str(item.get("suggestion", "Review converted Playwright step.")),
                }
            )
    return merged


def run_conversion_pipeline(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute the full Selenium -> Playwright conversion pipeline and return ConversionResult."""
    jsonschema.validate(instance=payload, schema=CONVERSION_REQUEST_SCHEMA)

    run_id = uuid.uuid4().hex[:10]
    source_code = payload["source_code"]
    source_filename = payload.get("source_filename") or "test_selenium.py"
    target_api = payload["target_api"]
    target_framework = payload["target_framework"]
    output_dir = payload["output_dir"]
    cfg = get_ollama_settings()
    model = payload.get("model") or cfg["model"]
    options = payload.get("options") or {}

    # Stage 1: Deterministic AST Analysis
    analysis = analyze_source(source_code, run_id=run_id)
    if not analysis["is_valid_python"]:
        return {
            "status": "error",
            "converted_code": "",
            "output_file_path": None,
            "report_file_path": None,
            "target_api": target_api,
            "target_framework": target_framework,
            "model_used": model,
            "validation": {
                "syntax_valid": False,
                "syntax_error": "; ".join(analysis["syntax_errors"]),
                "lint_warnings": [],
                "locator_integrity_passed": False,
                "missing_locators": [],
                "assertion_count_source": 0,
                "assertion_count_converted": 0,
            },
            "unsupported_or_manual_items": [],
            "conversion_summary": "Source code contains Python syntax errors.",
            "error": "Source Python syntax error: " + "; ".join(analysis["syntax_errors"]),
        }

    # Stage 2: Ollama Translation
    llm_result = convert_with_ollama(
        source_code=source_code,
        source_analysis=analysis,
        target_api=target_api,
        target_framework=target_framework,
        model=model,
        options=options,
        run_id=run_id,
    )
    converted_code = llm_result.get("converted_code", "")
    summary = llm_result.get("conversion_summary", "")
    llm_manual_items = llm_result.get("unsupported_or_manual_items", [])

    # Stage 3: Deterministic Validation & Bounded Repair Pass
    validation = validate_playwright_code(
        converted_code=converted_code,
        source_analysis=analysis,
        target_api=target_api,
        target_framework=target_framework,
    )

    if needs_repair(validation):
        repaired = repair_with_ollama(
            source_code=source_code,
            converted_code=converted_code,
            validation=validation,
            target_api=target_api,
            target_framework=target_framework,
            model=model,
            run_id=run_id,
        )
        candidate_code = repaired.get("converted_code", "")
        if candidate_code.strip():
            candidate_val = validate_playwright_code(
                converted_code=candidate_code,
                source_analysis=analysis,
                target_api=target_api,
                target_framework=target_framework,
            )
            # Keep repaired code if it fixed syntax or reduced warnings
            if candidate_val["syntax_valid"] or not validation["syntax_valid"]:
                converted_code = candidate_code
                validation = candidate_val
                if repaired.get("conversion_summary"):
                    summary = f"{summary} (Auto-repaired: {repaired['conversion_summary']})"
                llm_manual_items = [*llm_manual_items, *(repaired.get("unsupported_or_manual_items") or [])]

    manual_items = _merge_manual_items(llm_manual_items, extract_todo_items(converted_code))

    if not validation["syntax_valid"]:
        status = "error"
    elif validation["lint_warnings"] or not validation["locator_integrity_passed"] or manual_items:
        status = "partial"
    else:
        status = "success"

    result: dict[str, Any] = {
        "status": status,
        "converted_code": converted_code,
        "output_file_path": None,
        "report_file_path": None,
        "target_api": target_api,
        "target_framework": target_framework,
        "model_used": model,
        "validation": validation,
        "unsupported_or_manual_items": manual_items,
        "conversion_summary": summary,
        "error": validation["syntax_error"] if status == "error" else None,
    }

    # Stage 4: Write output .py + report to target output directory
    write_conversion_deliverables(output_dir=output_dir, source_filename=source_filename, result_payload=result)
    return result

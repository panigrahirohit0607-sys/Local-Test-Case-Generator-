"""Layer 3 Tool: Strict JSON extraction, normalization, and schema validation for TestCaseSuite."""

from __future__ import annotations

import json
import re
from typing import Any

import jsonschema

VALID_TYPES = ("Functional", "Negative", "Edge Case", "Boundary", "Security", "UI")
VALID_PRIORITIES = ("High", "Medium", "Low")

_TYPE_MAP = {
    "functional": "Functional",
    "positive": "Functional",
    "happy path": "Functional",
    "negative": "Negative",
    "error": "Negative",
    "edge case": "Edge Case",
    "edge_case": "Edge Case",
    "edge": "Edge Case",
    "boundary": "Boundary",
    "security": "Security",
    "ui": "UI",
}

_PRIORITY_MAP = {
    "high": "High",
    "critical": "High",
    "p0": "High",
    "p1": "High",
    "medium": "Medium",
    "normal": "Medium",
    "p2": "Medium",
    "low": "Low",
    "minor": "Low",
    "p3": "Low",
}

TEST_CASE_SUITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["feature_summary", "assumptions", "test_cases"],
    "additionalProperties": False,
    "properties": {
        "feature_summary": {"type": "string", "minLength": 1},
        "assumptions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "test_cases": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [
                    "id",
                    "title",
                    "type",
                    "priority",
                    "preconditions",
                    "steps",
                    "test_data",
                    "expected_result",
                ],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "minLength": 1},
                    "title": {"type": "string", "minLength": 1},
                    "type": {"type": "string", "enum": list(VALID_TYPES)},
                    "priority": {"type": "string", "enum": list(VALID_PRIORITIES)},
                    "preconditions": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "steps": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "minLength": 1},
                    },
                    "test_data": {"type": "string"},
                    "expected_result": {"type": "string", "minLength": 1},
                },
            },
        },
    },
}


class SchemaValidationError(Exception):
    """Raised when LLM output cannot be parsed or violates TestCaseSuite schema."""


def strip_markdown_fences(raw_text: str) -> str:
    """Remove optional ```json fences and extract the outer JSON object if wrapped in prose."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return cleaned


def _coerce_str_list(value: Any) -> list[str]:
    """Coerce string/list values into a clean list of non-empty strings."""
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def normalize_suite(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize minor LLM structural variations before strict JSON Schema validation."""
    raw_cases = payload.get("test_cases")
    if not isinstance(raw_cases, list):
        raw_cases = []

    normalized_cases: list[dict[str, Any]] = []
    for idx, case in enumerate(raw_cases, start=1):
        if not isinstance(case, dict):
            continue

        raw_type = str(case.get("type", "Functional")).strip()
        raw_priority = str(case.get("priority", "Medium")).strip()
        raw_test_data = case.get("test_data", "")
        if isinstance(raw_test_data, (dict, list)):
            test_data_str = json.dumps(raw_test_data, ensure_ascii=False)
        else:
            test_data_str = str(raw_test_data or "").strip()

        normalized_cases.append(
            {
                "id": str(case.get("id") or f"TC-{idx:03d}").strip(),
                "title": str(case.get("title", "")).strip(),
                "type": _TYPE_MAP.get(raw_type.lower(), raw_type),
                "priority": _PRIORITY_MAP.get(raw_priority.lower(), raw_priority),
                "preconditions": _coerce_str_list(case.get("preconditions", [])),
                "steps": _coerce_str_list(case.get("steps", [])),
                "test_data": test_data_str,
                "expected_result": str(case.get("expected_result", "")).strip(),
            }
        )

    return {
        "feature_summary": str(payload.get("feature_summary", "")).strip(),
        "assumptions": _coerce_str_list(payload.get("assumptions", [])),
        "test_cases": normalized_cases,
    }


def validate_and_parse(raw_text: str) -> dict[str, Any]:
    """Parse raw LLM output and validate strictly against TEST_CASE_SUITE_SCHEMA."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise SchemaValidationError("Model output was empty.")

    cleaned = strip_markdown_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise SchemaValidationError(f"Invalid JSON syntax: {exc}") from exc

    if not isinstance(parsed, dict):
        raise SchemaValidationError("Root JSON payload must be an object.")

    normalized = normalize_suite(parsed)
    try:
        jsonschema.validate(instance=normalized, schema=TEST_CASE_SUITE_SCHEMA)
    except jsonschema.ValidationError as exc:
        location = " -> ".join(str(p) for p in exc.path) or "root"
        raise SchemaValidationError(f"Schema mismatch at '{location}': {exc.message}") from exc

    return normalized

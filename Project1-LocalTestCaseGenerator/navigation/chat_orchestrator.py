"""Layer 2 Navigation: Orchestrates template loading, Ollama calls, schema validation, and retries."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.exporter import to_markdown
from tools.ollama_client import OllamaConfig, OllamaError, generate_chat, load_ollama_config
from tools.schema_validator import SchemaValidationError, validate_and_parse
from tools.template_loader import TemplateError, render_template

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / ".tmp"
TRACE_PATH = TMP_DIR / "last_generation_trace.json"


def _write_trace(trace: dict[str, Any]) -> None:
    """Persist intermediate generation trace into .tmp/ without interrupting execution."""
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    TRACE_PATH.write_text(json.dumps(trace, indent=2, ensure_ascii=False), encoding="utf-8")


def _build_messages(
    rendered_prompt: str,
    history: list[dict[str, str]] | None = None,
    max_history_turns: int = 4,
) -> list[dict[str, str]]:
    """Assemble bounded chat history followed by the template-rendered user prompt."""
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "You are a deterministic QA test case generator. "
                "Always reply with strictly valid JSON matching the requested schema."
            ),
        }
    ]
    if history:
        for item in history[-max_history_turns:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content.strip()})

    messages.append({"role": "user", "content": rendered_prompt})
    return messages


def _error_response(
    model_used: str,
    attempts: int,
    error_message: str,
) -> dict[str, Any]:
    """Build a deterministic Chat API error response matching gemini.md Section 3.4."""
    return {
        "status": "error",
        "model_used": model_used,
        "attempts": attempts,
        "data": None,
        "markdown_view": "",
        "error": error_message,
    }


def generate_test_cases(
    user_input: str,
    model: str | None = None,
    history: list[dict[str, str]] | None = None,
    max_retries: int = 2,
    template_path: Path | None = None,
    config: OllamaConfig | None = None,
) -> dict[str, Any]:
    """Generate schema-validated test cases from user input using the stored template and Ollama."""
    cfg = config or load_ollama_config()
    selected_model = (model or cfg.default_model).strip() or cfg.default_model

    try:
        rendered_prompt = render_template(user_input, template_path=template_path)
    except TemplateError as exc:
        _write_trace(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "error",
                "model": selected_model,
                "attempts": 0,
                "error": str(exc),
            }
        )
        return _error_response(selected_model, 0, str(exc))

    messages = _build_messages(rendered_prompt, history=history)
    trace: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": selected_model,
        "attempts": [],
        "status": "pending",
    }

    last_error = "Unknown validation error."
    total_attempts = max_retries + 1

    for attempt in range(1, total_attempts + 1):
        try:
            llm_result = generate_chat(
                messages=messages,
                model=selected_model,
                temperature=0.2,
                json_mode=True,
                config=cfg,
            )
        except OllamaError as exc:
            trace["status"] = "error"
            trace["attempts"].append({"attempt": attempt, "ollama_error": str(exc)})
            _write_trace(trace)
            return _error_response(selected_model, attempt, str(exc))

        raw_content = llm_result["content"]
        model_used = llm_result.get("model", selected_model)

        try:
            validated_suite = validate_and_parse(raw_content)
            markdown_view = to_markdown(validated_suite)
            trace["status"] = "ok"
            trace["attempts"].append(
                {
                    "attempt": attempt,
                    "valid": True,
                    "test_case_count": len(validated_suite["test_cases"]),
                    "total_duration_ns": llm_result.get("total_duration_ns"),
                }
            )
            _write_trace(trace)
            return {
                "status": "ok",
                "model_used": model_used,
                "attempts": attempt,
                "data": validated_suite,
                "markdown_view": markdown_view,
                "error": None,
            }
        except SchemaValidationError as exc:
            last_error = str(exc)
            trace["attempts"].append(
                {
                    "attempt": attempt,
                    "valid": False,
                    "validation_error": last_error,
                    "raw_preview": raw_content[:500],
                }
            )
            if attempt < total_attempts:
                # Self-healing repair prompt feeds the exact validation error back to Ollama.
                messages.append({"role": "assistant", "content": raw_content})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous output failed JSON schema validation: {last_error}. "
                            "Fix the output and return ONLY a valid JSON object matching the exact schema."
                        ),
                    }
                )

    trace["status"] = "error"
    trace["error"] = last_error
    _write_trace(trace)
    return _error_response(
        selected_model,
        total_attempts,
        f"Failed schema validation after {total_attempts} attempts: {last_error}",
    )

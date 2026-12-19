"""Automated unit & integration tests for the A.N.T. 3-layer test case generator."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

from navigation.chat_orchestrator import generate_test_cases
from navigation.server import create_server
from tools.exporter import to_csv, to_json, to_markdown
from tools.ollama_client import OllamaConfig, OllamaError
from tools.schema_validator import SchemaValidationError, validate_and_parse
from tools.template_loader import TemplateError, load_template, render_template

SAMPLE_VALID_SUITE = {
    "feature_summary": "User login with email and password",
    "assumptions": ["Users already have registered accounts"],
    "test_cases": [
        {
            "id": "TC-001",
            "title": "Valid login redirects to dashboard",
            "type": "Functional",
            "priority": "High",
            "preconditions": ["User account exists"],
            "steps": ["Enter valid email", "Enter valid password", "Click Login"],
            "test_data": "email=qa@example.com, password=ValidPass!1",
            "expected_result": "User is authenticated and redirected to dashboard",
        },
        {
            "id": "TC-002",
            "title": "Invalid password displays error",
            "type": "Negative",
            "priority": "High",
            "preconditions": ["User account exists"],
            "steps": ["Enter valid email", "Enter wrong password", "Click Login"],
            "test_data": "email=qa@example.com, password=WrongPass",
            "expected_result": "Login fails with 'Invalid credentials' message",
        },
    ],
}


def test_template_loader_renders_user_input() -> None:
    template = load_template()
    assert "{{USER_INPUT}}" in template
    rendered = render_template("Login page with 2FA")
    assert "Login page with 2FA" in rendered
    assert "{{USER_INPUT}}" not in rendered


def test_template_loader_rejects_empty_input() -> None:
    with pytest.raises(TemplateError):
        render_template("   ")


def test_template_loader_rejects_missing_placeholder(tmp_path: Path) -> None:
    bad_template = tmp_path / "bad.md"
    bad_template.write_text("No placeholder here", encoding="utf-8")
    with pytest.raises(TemplateError):
        load_template(bad_template)


def test_schema_validator_accepts_fenced_and_normalized_payload() -> None:
    fenced = (
        "Here is your JSON:\n```json\n"
        + json.dumps(
            {
                "feature_summary": "Password reset",
                "assumptions": "Single-use reset link",
                "test_cases": [
                    {
                        "title": "Request reset email",
                        "type": "positive",
                        "priority": "p1",
                        "preconditions": "User registered",
                        "steps": "Submit email on forgot-password form",
                        "test_data": {"email": "qa@example.com"},
                        "expected_result": "Reset email queued",
                    }
                ],
            }
        )
        + "\n```"
    )
    parsed = validate_and_parse(fenced)
    assert parsed["assumptions"] == ["Single-use reset link"]
    tc = parsed["test_cases"][0]
    assert tc["id"] == "TC-001"
    assert tc["type"] == "Functional"
    assert tc["priority"] == "High"
    assert tc["preconditions"] == ["User registered"]
    assert tc["steps"] == ["Submit email on forgot-password form"]
    assert '"email"' in tc["test_data"]


def test_schema_validator_rejects_invalid_json() -> None:
    with pytest.raises(SchemaValidationError):
        validate_and_parse("{not valid json")


def test_exporters_produce_expected_formats() -> None:
    md = to_markdown(SAMPLE_VALID_SUITE)
    assert "### Feature Summary" in md
    assert "| TC-001 |" in md
    assert "#### TC-002:" in md

    csv_text = to_csv(SAMPLE_VALID_SUITE)
    assert "id,title,type,priority,preconditions,steps,test_data,expected_result" in csv_text
    assert "TC-001" in csv_text

    json_text = to_json(SAMPLE_VALID_SUITE)
    assert json.loads(json_text)["feature_summary"] == SAMPLE_VALID_SUITE["feature_summary"]


def test_orchestrator_self_healing_retry_succeeds() -> None:
    cfg = OllamaConfig(base_url="http://localhost:11434", default_model="llama3.2", timeout_seconds=30)
    responses = [
        {"model": "llama3.2", "content": '{"feature_summary": "Login", "test_cases": []}'},
        {"model": "llama3.2", "content": json.dumps(SAMPLE_VALID_SUITE)},
    ]

    with patch("navigation.chat_orchestrator.generate_chat", side_effect=responses) as mock_chat:
        result = generate_test_cases("Login feature", config=cfg, max_retries=2)

    assert result["status"] == "ok"
    assert result["attempts"] == 2
    assert result["model_used"] == "llama3.2"
    assert len(result["data"]["test_cases"]) == 2
    assert "TC-001" in result["markdown_view"]
    assert mock_chat.call_count == 2


def test_orchestrator_handles_empty_input_without_calling_ollama() -> None:
    with patch("navigation.chat_orchestrator.generate_chat") as mock_chat:
        result = generate_test_cases("   ")

    assert result["status"] == "error"
    assert result["attempts"] == 0
    assert mock_chat.call_count == 0


def test_orchestrator_handles_ollama_unreachable() -> None:
    cfg = OllamaConfig(base_url="http://localhost:11434", default_model="llama3.2", timeout_seconds=5)
    with patch(
        "navigation.chat_orchestrator.generate_chat",
        side_effect=OllamaError("Unable to reach Ollama"),
    ):
        result = generate_test_cases("Search bar", config=cfg)

    assert result["status"] == "error"
    assert "Unable to reach Ollama" in result["error"]


def test_http_server_health_template_generate_and_export() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with patch("navigation.server.check_health", return_value={"reachable": True, "installed_models": ["llama3.2:latest"]}):
            health_resp = requests.get(f"{base_url}/api/health", timeout=5)
            assert health_resp.status_code == 200
            assert health_resp.json()["reachable"] is True

        tpl_resp = requests.get(f"{base_url}/api/template", timeout=5)
        assert tpl_resp.status_code == 200
        assert "{{USER_INPUT}}" in tpl_resp.json()["template"]

        with patch(
            "navigation.chat_orchestrator.generate_chat",
            return_value={"model": "llama3.2", "content": json.dumps(SAMPLE_VALID_SUITE)},
        ):
            gen_resp = requests.post(
                f"{base_url}/api/generate",
                json={"user_input": "Login feature", "model": "llama3.2"},
                timeout=5,
            )
            assert gen_resp.status_code == 200
            payload = gen_resp.json()
            assert payload["status"] == "ok"
            assert len(payload["data"]["test_cases"]) == 2

        export_resp = requests.post(
            f"{base_url}/api/export",
            json={"format": "csv", "data": SAMPLE_VALID_SUITE},
            timeout=5,
        )
        assert export_resp.status_code == 200
        assert "TC-001" in export_resp.text

        index_resp = requests.get(f"{base_url}/", timeout=5)
        assert index_resp.status_code == 200
        assert "Local TestCase Generator" in index_resp.text

        css_resp = requests.get(f"{base_url}/styles.css", timeout=5)
        assert css_resp.status_code == 200
        assert "text/css" in css_resp.headers.get("Content-Type", "")

        js_resp = requests.get(f"{base_url}/app.js", timeout=5)
        assert js_resp.status_code == 200
        assert "javascript" in js_resp.headers.get("Content-Type", "")
    finally:
        server.shutdown()
        server.server_close()

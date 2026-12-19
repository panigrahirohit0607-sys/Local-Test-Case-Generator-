"""Phase 2 (Link) verification & minimal handshake script for local Ollama API."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / ".tmp"
HANDSHAKE_OUTPUT = TMP_DIR / "ollama_handshake.json"


def load_config() -> dict[str, str | int]:
    """Load Ollama connection settings from .env with safe local defaults."""
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        "target_model": os.getenv("OLLAMA_MODEL", "llama3.2"),
        "fallback_model": os.getenv("OLLAMA_FALLBACK_MODEL", "llama3:latest"),
        "timeout_seconds": int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
    }


def fetch_installed_models(base_url: str, timeout: int = 5) -> list[str]:
    """Verify Ollama API reachability via GET /api/tags and return installed model names."""
    response = requests.get(f"{base_url}/api/tags", timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    return [m["name"] for m in payload.get("models", []) if "name" in m]


def run_chat_handshake(base_url: str, model: str, timeout: int) -> dict:
    """Send a minimal structured JSON chat request to verify model inference."""
    request_body = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [
            {
                "role": "system",
                "content": "Return ONLY a valid JSON object with keys 'status' and 'model'.",
            },
            {
                "role": "user",
                "content": "Respond with {\"status\": \"ok\", \"model\": \"" + model + "\"}.",
            },
        ],
    }
    response = requests.post(
        f"{base_url}/api/chat",
        json=request_body,
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    raw_content = data.get("message", {}).get("content", "")
    parsed_json = json.loads(raw_content)
    return {
        "model": data.get("model", model),
        "raw_content": raw_content,
        "parsed_json": parsed_json,
        "total_duration_ns": data.get("total_duration"),
    }


def main() -> int:
    """Execute Phase 2 Ollama connectivity verification and handshake."""
    config = load_config()
    base_url = str(config["base_url"])
    target_model = str(config["target_model"])
    fallback_model = str(config["fallback_model"])
    timeout = int(config["timeout_seconds"])

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ollama_base_url": base_url,
        "target_model": target_model,
        "server_reachable": False,
        "installed_models": [],
        "target_model_installed": False,
        "handshake_model_used": None,
        "handshake_passed": False,
        "handshake_result": None,
        "error": None,
    }

    try:
        installed = fetch_installed_models(base_url, timeout=5)
        report["server_reachable"] = True
        report["installed_models"] = installed
    except requests.RequestException as exc:
        report["error"] = f"Ollama server unreachable at {base_url}: {exc}"
        HANDSHAKE_OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"[FAIL] {report['error']}")
        return 1

    target_installed = any(
        name == target_model or name.startswith(f"{target_model}:")
        for name in installed
    )
    report["target_model_installed"] = target_installed

    model_to_test = target_model if target_installed else (
        fallback_model if fallback_model in installed else (installed[0] if installed else "")
    )

    if not model_to_test:
        report["error"] = "Ollama is running, but no models are installed."
        HANDSHAKE_OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"[FAIL] {report['error']}")
        return 1

    report["handshake_model_used"] = model_to_test
    try:
        handshake = run_chat_handshake(base_url, model_to_test, timeout=timeout)
        report["handshake_passed"] = True
        report["handshake_result"] = handshake
    except (requests.RequestException, json.JSONDecodeError) as exc:
        report["error"] = f"Handshake failed for model '{model_to_test}': {exc}"
        HANDSHAKE_OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"[FAIL] {report['error']}")
        return 1

    HANDSHAKE_OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[OK] Ollama reachable at {base_url}")
    print(f"[OK] Installed models: {', '.join(installed)}")
    if not target_installed:
        print(
            f"[WARN] Target model '{target_model}' is NOT installed locally. "
            f"Run: ollama pull {target_model}"
        )
    print(f"[OK] /api/chat JSON handshake succeeded using '{model_to_test}': {handshake['parsed_json']}")
    print(f"[OK] Report saved to {HANDSHAKE_OUTPUT}")
    return 0 if target_installed else 2


if __name__ == "__main__":
    sys.exit(main())

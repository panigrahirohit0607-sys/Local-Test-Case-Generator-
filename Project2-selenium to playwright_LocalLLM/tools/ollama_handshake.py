"""Phase 2 Link Handshake: Verify Ollama REST API connectivity and target model availability."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv


def load_config() -> dict[str, Any]:
    """Load Ollama settings from .env in project root."""
    project_root = Path(__file__).resolve().parent.parent
    load_dotenv(project_root / ".env")
    return {
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        "model": os.getenv("OLLAMA_MODEL", "codellama:latest"),
        "timeout": int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
    }


def check_ollama_health(base_url: str, timeout: int = 10) -> list[str]:
    """Query Ollama /api/tags and return installed model names."""
    resp = requests.get(f"{base_url}/api/tags", timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    return [m.get("name", "") for m in data.get("models", []) if m.get("name")]


def model_matches(target: str, available_models: list[str]) -> str | None:
    """Return the exact installed model name matching target (handling :latest tag)."""
    if target in available_models:
        return target
    target_base = target.split(":")[0]
    for name in available_models:
        if name == target_base or name.split(":")[0] == target_base:
            return name
    return None


def test_generation(base_url: str, model: str, timeout: int = 60) -> str:
    """Send a minimal prompt to /api/generate to verify inference works."""
    payload = {
        "model": model,
        "prompt": "Reply with exactly: OLLAMA_LINK_OK",
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": 16},
    }
    resp = requests.post(f"{base_url}/api/generate", json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def run_handshake() -> dict[str, Any]:
    """Execute full Ollama handshake and return structured status."""
    cfg = load_config()
    result: dict[str, Any] = {
        "base_url": cfg["base_url"],
        "requested_model": cfg["model"],
        "available_models": [],
        "matched_model": None,
        "inference_ok": False,
        "sample_response": "",
        "error": None,
    }
    try:
        models = check_ollama_health(cfg["base_url"], timeout=10)
        result["available_models"] = models
        matched = model_matches(cfg["model"], models)
        result["matched_model"] = matched
        if not matched:
            result["error"] = (
                f"Model '{cfg['model']}' is not installed in Ollama. "
                f"Available models: {models}. Run: ollama pull {cfg['model']}"
            )
            return result

        sample = test_generation(cfg["base_url"], matched, timeout=cfg["timeout"])
        result["sample_response"] = sample
        result["inference_ok"] = bool(sample)
        return result
    except Exception as exc:
        result["error"] = str(exc)
        return result


if __name__ == "__main__":
    output = run_handshake()
    print(json.dumps(output, indent=2))
    sys.exit(0 if output["inference_ok"] else 1)

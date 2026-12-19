"""Layer 3 Tool: Deterministic HTTP client for local Ollama inference."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class OllamaError(Exception):
    """Raised when Ollama is unreachable, returns HTTP errors, or lacks the requested model."""


@dataclass(frozen=True)
class OllamaConfig:
    """Configuration loaded from .env for connecting to local Ollama."""

    base_url: str
    default_model: str
    timeout_seconds: int


def load_ollama_config() -> OllamaConfig:
    """Load Ollama settings from .env with safe local defaults."""
    load_dotenv(PROJECT_ROOT / ".env")
    return OllamaConfig(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        default_model=os.getenv("OLLAMA_MODEL", "llama3.2"),
        timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
    )


def list_models(config: OllamaConfig | None = None) -> list[str]:
    """Fetch installed Ollama model names via GET /api/tags."""
    cfg = config or load_ollama_config()
    try:
        response = requests.get(f"{cfg.base_url}/api/tags", timeout=5)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise OllamaError(f"Unable to reach Ollama at {cfg.base_url}: {exc}") from exc

    payload = response.json()
    return [m["name"] for m in payload.get("models", []) if isinstance(m, dict) and "name" in m]


def is_model_installed(model: str, installed_models: list[str]) -> bool:
    """Check whether a requested model tag (with or without :latest) is installed."""
    return any(name == model or name.startswith(f"{model}:") for name in installed_models)


def check_health(model: str | None = None, config: OllamaConfig | None = None) -> dict[str, Any]:
    """Return Ollama server health, installed models, and target model readiness."""
    cfg = config or load_ollama_config()
    target_model = model or cfg.default_model
    try:
        installed = list_models(cfg)
    except OllamaError as exc:
        return {
            "reachable": False,
            "base_url": cfg.base_url,
            "default_model": cfg.default_model,
            "target_model": target_model,
            "target_model_installed": False,
            "installed_models": [],
            "error": str(exc),
        }

    return {
        "reachable": True,
        "base_url": cfg.base_url,
        "default_model": cfg.default_model,
        "target_model": target_model,
        "target_model_installed": is_model_installed(target_model, installed),
        "installed_models": installed,
        "error": None,
    }


def generate_chat(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.2,
    json_mode: bool = True,
    config: OllamaConfig | None = None,
) -> dict[str, Any]:
    """Invoke Ollama /api/chat and return the raw assistant message content and metadata."""
    cfg = config or load_ollama_config()
    selected_model = (model or cfg.default_model).strip() or cfg.default_model

    body: dict[str, Any] = {
        "model": selected_model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_mode:
        body["format"] = "json"

    try:
        response = requests.post(
            f"{cfg.base_url}/api/chat",
            json=body,
            timeout=cfg.timeout_seconds,
        )
        if response.status_code == 404:
            raise OllamaError(
                f"Model '{selected_model}' not found in Ollama. Run: ollama pull {selected_model}"
            )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise OllamaError(f"Ollama /api/chat request failed: {exc}") from exc

    data = response.json()
    content = data.get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise OllamaError("Ollama returned an empty response body.")

    return {
        "model": data.get("model", selected_model),
        "content": content,
        "total_duration_ns": data.get("total_duration"),
    }

"""Local HTTP Server & API for the Selenium-to-Playwright Converter Web UI."""

from __future__ import annotations

import json
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import jsonschema
import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.converter_pipeline import run_conversion_pipeline
from tools.ollama_handshake import check_ollama_health, model_matches

UI_DIR = PROJECT_ROOT / "ui"


def _load_server_config() -> dict[str, Any]:
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    return {
        "host": os.getenv("UI_HOST", "127.0.0.1"),
        "port": int(os.getenv("UI_PORT", "8000")),
        "ollama_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        "default_model": os.getenv("OLLAMA_MODEL", "codellama:latest"),
        "default_output_dir": os.getenv("DEFAULT_OUTPUT_DIR", "./converted_tests"),
    }


class ConverterHTTPHandler(BaseHTTPRequestHandler):
    """Serves static UI files and JSON REST endpoints (/api/health, /api/convert)."""

    server_version = "SeleniumToPlaywrightHTTP/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        sys.stdout.write(f"[HTTP] {self.address_string()} - {format % args}\n")

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, filepath: Path, content_type: str) -> None:
        if not filepath.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        data = filepath.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in {"/", "/index.html"}:
            self._serve_file(UI_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/styles.css":
            self._serve_file(UI_DIR / "styles.css", "text/css; charset=utf-8")
        elif path == "/app.js":
            self._serve_file(UI_DIR / "app.js", "application/javascript; charset=utf-8")
        elif path == "/api/health":
            cfg = _load_server_config()
            try:
                models = check_ollama_health(cfg["ollama_url"], timeout=5)
                matched = model_matches(cfg["default_model"], models)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ollama_connected": True,
                        "ollama_url": cfg["ollama_url"],
                        "default_model": matched or cfg["default_model"],
                        "model_installed": matched is not None,
                        "available_models": models,
                        "default_output_dir": cfg["default_output_dir"],
                    },
                )
            except Exception as exc:
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ollama_connected": False,
                        "ollama_url": cfg["ollama_url"],
                        "default_model": cfg["default_model"],
                        "model_installed": False,
                        "available_models": [],
                        "default_output_dir": cfg["default_output_dir"],
                        "error": str(exc),
                    },
                )
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path != "/api/convert":
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length).decode("utf-8")
            payload = json.loads(raw_body)
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": f"Invalid JSON body: {exc}"})
            return

        try:
            result = run_conversion_pipeline(payload)
            self._send_json(HTTPStatus.OK, result)
        except jsonschema.ValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": f"Schema validation failed: {exc.message}"})
        except requests.RequestException as exc:
            self._send_json(
                HTTPStatus.BAD_GATEWAY,
                {"status": "error", "error": f"Ollama API communication failed: {exc}"},
            )
        except Exception as exc:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"status": "error", "error": f"Conversion pipeline error: {exc}"},
            )


def main() -> None:
    cfg = _load_server_config()
    server = ThreadingHTTPServer((cfg["host"], cfg["port"]), ConverterHTTPHandler)
    print(f"Selenium -> Playwright Converter UI running at http://{cfg['host']}:{cfg['port']}")
    print(f"Ollama URL: {cfg['ollama_url']} | Default Model: {cfg['default_model']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()

"""Layer 2 Navigation: Local HTTP server exposing API endpoints and serving ui/."""

from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from navigation.chat_orchestrator import generate_test_cases
from tools.exporter import to_csv, to_json, to_markdown
from tools.ollama_client import check_health
from tools.schema_validator import SchemaValidationError, validate_and_parse
from tools.template_loader import TemplateError, load_template

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UI_DIR = PROJECT_ROOT / "ui"


class AppRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler for test case generation API and static Chat UI files."""

    server_version = "LocalTestCaseGenerator/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        """Keep server logs concise on stdout."""
        print(f"[HTTP] {self.address_string()} - {format % args}")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, encoded, "application/json; charset=utf-8")

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_GET(self) -> None:
        """Handle GET API routes and static UI assets."""
        path = urlparse(self.path).path

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, check_health())
            return

        if path == "/api/template":
            try:
                content = load_template()
                self._send_json(HTTPStatus.OK, {"status": "ok", "template": content})
            except TemplateError as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"status": "error", "error": str(exc)})
            return

        self._serve_ui(path)

    def do_POST(self) -> None:
        """Handle POST API routes for test case generation and export."""
        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": f"Invalid JSON request: {exc}"})
            return

        if path == "/api/generate":
            result = generate_test_cases(
                user_input=str(body.get("user_input", "")),
                model=body.get("model"),
                history=body.get("history"),
            )
            status = HTTPStatus.OK if result["status"] == "ok" else HTTPStatus.BAD_REQUEST
            if result["error"] and "Unable to reach Ollama" in result["error"]:
                status = HTTPStatus.SERVICE_UNAVAILABLE
            self._send_json(status, result)
            return

        if path == "/api/export":
            self._handle_export(body)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "error": f"Unknown endpoint: {path}"})

    def _handle_export(self, body: dict[str, Any]) -> None:
        export_format = str(body.get("format", "json")).lower().strip()
        raw_data = body.get("data")
        if not isinstance(raw_data, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": "Field 'data' must be a TestCaseSuite object."})
            return

        try:
            validated = validate_and_parse(json.dumps(raw_data))
        except SchemaValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": str(exc)})
            return

        exporters = {
            "csv": (to_csv, "text/csv; charset=utf-8", "test_cases.csv"),
            "markdown": (to_markdown, "text/markdown; charset=utf-8", "test_cases.md"),
            "md": (to_markdown, "text/markdown; charset=utf-8", "test_cases.md"),
            "json": (to_json, "application/json; charset=utf-8", "test_cases.json"),
        }
        if export_format not in exporters:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"status": "error", "error": f"Unsupported export format '{export_format}'."},
            )
            return

        formatter, mime, filename = exporters[export_format]
        content = formatter(validated).encode("utf-8")
        self._send_bytes(
            HTTPStatus.OK,
            content,
            mime,
            extra_headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def _serve_ui(self, request_path: str) -> None:
        rel_path = "index.html" if request_path in ("", "/") else request_path.lstrip("/")
        target = (UI_DIR / rel_path).resolve()

        # Prevent path traversal outside ui/
        if not str(target).startswith(str(UI_DIR.resolve())) or not target.is_file():
            if request_path in ("", "/"):
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "message": "Phase 3 API server is running. UI will be added in Phase 4 (Stylize).",
                        "endpoints": ["GET /api/health", "GET /api/template", "POST /api/generate", "POST /api/export"],
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "error": "File not found."})
            return

        mime, _ = mimetypes.guess_type(str(target))
        self._send_bytes(
            HTTPStatus.OK,
            target.read_bytes(),
            mime or "application/octet-stream",
        )


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), AppRequestHandler)


def main() -> None:
    """Start the local HTTP server."""
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8000"))
    server = create_server(host=host, port=port)
    print(f"[OK] Local Test Case Generator running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Shutting down server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

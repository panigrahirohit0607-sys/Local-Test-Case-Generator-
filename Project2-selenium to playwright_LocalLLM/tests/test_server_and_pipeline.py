"""Integration tests for converter_pipeline and local HTTP server routes (with mocked Ollama)."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from tools.converter_pipeline import run_conversion_pipeline
from tools.server import ConverterHTTPHandler

SAMPLE_CODE = """import pytest
from selenium.webdriver.common.by import By

def test_home(driver):
    driver.get("https://example.com")
    driver.find_element(By.ID, "start").click()
    assert "Example" in driver.title
"""


def test_pipeline_repairs_js_camelcase_and_writes_output(tmp_path: Path):
    bad_then_good = [
        {
            "converted_code": (
                "from playwright.sync_api import Page, expect\n\n"
                "def test_home(page: Page):\n"
                "    page.goto('https://example.com')\n"
                "    page.locator('#start').click()\n"
                "    expect(page).toHaveTitle('Example')\n"
            ),
            "conversion_summary": "Initial conversion.",
            "unsupported_or_manual_items": [],
            "model_used": "codellama:latest",
        },
        {
            "converted_code": (
                "from playwright.sync_api import Page, expect\n\n"
                "def test_home(page: Page):\n"
                "    page.goto('https://example.com')\n"
                "    page.locator('#start').click()\n"
                "    expect(page).to_have_title('Example')\n"
            ),
            "conversion_summary": "Fixed camelCase expect method.",
            "unsupported_or_manual_items": [],
            "model_used": "codellama:latest",
        },
    ]

    with (
        patch("tools.converter_pipeline.convert_with_ollama", return_value=bad_then_good[0]),
        patch("tools.converter_pipeline.repair_with_ollama", return_value=bad_then_good[1]) as repair_mock,
    ):
        result = run_conversion_pipeline(
            {
                "source_code": SAMPLE_CODE,
                "source_filename": "test_home.py",
                "target_api": "sync",
                "target_framework": "pytest-playwright",
                "output_dir": str(tmp_path),
                "model": "codellama:latest",
            }
        )

    assert repair_mock.called
    assert result["status"] == "success"
    assert result["validation"]["syntax_valid"] is True
    assert result["validation"]["locator_integrity_passed"] is True
    assert Path(result["output_file_path"]).is_file()
    assert Path(result["report_file_path"]).is_file()


def test_http_server_serves_ui_and_api(tmp_path: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), ConverterHTTPHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "Selenium" in html and "Playwright" in html

        mock_llm = {
            "converted_code": (
                "from playwright.sync_api import Page, expect\n\n"
                "def test_home(page: Page):\n"
                "    page.goto('https://example.com')\n"
                "    page.locator('#start').click()\n"
                "    expect(page).to_have_title('Example')\n"
            ),
            "conversion_summary": "Converted cleanly.",
            "unsupported_or_manual_items": [],
            "model_used": "codellama:latest",
        }

        req_body = json.dumps(
            {
                "source_code": SAMPLE_CODE,
                "source_filename": "test_home.py",
                "target_api": "sync",
                "target_framework": "pytest-playwright",
                "output_dir": str(tmp_path / "out"),
                "model": "codellama:latest",
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/convert",
            data=req_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with patch("tools.converter_pipeline.convert_with_ollama", return_value=mock_llm):
            with urllib.request.urlopen(req) as resp:
                assert resp.status == 200
                data = json.loads(resp.read().decode("utf-8"))
                assert data["status"] == "success"
                assert Path(data["output_file_path"]).is_file()
    finally:
        server.shutdown()
        server.server_close()

"""Ollama Local LLM Converter for Selenium Python -> Playwright Python."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / ".tmp"


def get_ollama_settings() -> dict[str, Any]:
    """Load Ollama connection configuration from .env."""
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    return {
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        "model": os.getenv("OLLAMA_MODEL", "codellama:latest"),
        "timeout": int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
    }


def _target_instructions(target_api: str, target_framework: str) -> str:
    """Return strict target mode rules and a 1-shot Playwright Python pattern."""
    if target_api == "sync" and target_framework == "pytest-playwright":
        return (
            "- Target Mode: SYNC Playwright with pytest-playwright fixtures.\n"
            "- Import: `import re` (if needed) and `from playwright.sync_api import Page, expect`.\n"
            "- Replace Selenium driver setup/teardown with `def test_name(page: Page):` directly.\n"
            "- NEVER use `@pytest.mark.parametrize('page', ...)` or `pytest.get_fixture_value`.\n"
            "- Use synchronous calls (`page.goto(...)`, `page.locator(...).click()`, `expect(...).to_be_visible()`).\n"
            "- Reference Pattern (syntax only — NEVER copy these placeholder strings; always use exact URLs, selectors, and assertion text from the source code):\n"
            "  ```python\n"
            "  import re\n"
            "  from playwright.sync_api import Page, expect\n\n"
            "  def test_sample(page: Page):\n"
            "      page.goto('<SOURCE_URL>')\n"
            "      page.locator('#<SOURCE_ID>').click()\n"
            "      page.locator(\"[name='<SOURCE_NAME>']\").select_option('<VALUE>')\n"
            "      page.locator('//<SOURCE_XPATH>').hover()\n"
            "      expect(page).to_have_title(re.compile('<SOURCE_TITLE_TEXT>'))\n"
            "      expect(page.locator('#<STATUS_ID>')).to_be_visible()\n"
            "  ```"
        )
    if target_api == "async" and target_framework == "pytest-playwright":
        return (
            "- Target Mode: ASYNC Playwright with pytest.\n"
            "- Import: `import pytest`, `import re` (if needed), and `from playwright.async_api import Page, expect`.\n"
            "- Use `async def test_*(page: Page):` and `await` on all Playwright calls and `await expect(...).to_be_visible()`.\n"
            "- NEVER use `@pytest.mark.parametrize('page', ...)` or `pytest.get_fixture_value`.\n"
            "- Add `# Note: run with pytest-asyncio / async pytest-playwright fixture configuration` at the top if needed."
        )
    if target_api == "sync" and target_framework == "standalone":
        return (
            "- Target Mode: SYNC Playwright standalone Python script.\n"
            "- Import: `from playwright.sync_api import sync_playwright, expect`.\n"
            "- Wrap execution with `with sync_playwright() as p:` -> `browser = p.chromium.launch(headless=True)` -> `context = browser.new_context()` -> `page = context.new_page()`, and close browser cleanly.\n"
            "- Convert all test functions/steps into runnable functions called from `if __name__ == '__main__':` (or preserve functions and invoke them cleanly). Do NOT use async/await."
        )
    return (
        "- Target Mode: ASYNC Playwright standalone Python script.\n"
        "- Import: `import asyncio` and `from playwright.async_api import async_playwright, expect`.\n"
        "- Wrap execution in `async def main():` using `async with async_playwright() as p:` and `await` on every Playwright coroutine, ending with `if __name__ == '__main__': asyncio.run(main())`."
    )


def build_conversion_prompts(
    source_code: str,
    source_analysis: dict[str, Any],
    target_api: str,
    target_framework: str,
    options: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Construct strict system and user prompts grounded in AST facts."""
    opts = options or {}
    preserve_comments = opts.get("preserve_comments", True)
    use_web_first = opts.get("use_web_first_assertions", True)
    strict_no_hallucination = opts.get("strict_no_hallucination", True)

    system_prompt = (
        "Convert Selenium Python code to idiomatic Playwright Python.\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        '{"converted_code": "<python code>", "conversion_summary": "<1 short sentence, max 20 words, NEVER repeat prompt rules>", '
        '"unsupported_or_manual_items": [{"line": 1, "pattern": "...", "reason": "...", "suggestion": "..."}]}\n\n'
        "Rules:\n"
        "1. Python snake_case ONLY: `to_be_visible()`, `to_be_hidden()`, `to_have_text()`, `to_contain_text()`, `to_have_url()`, `to_have_title()`, `wait_for()`. NEVER JS camelCase (`toBeVisible`, `toHaveText`) or `.to_contain(...)`.\n"
        "2. Locators: `By.ID`->`#x`, `By.NAME`->`[name='x']` (NEVER `'name=x'`), `By.XPATH`->exact `//...`, `By.CSS_SELECTOR`->exact CSS, `By.CLASS_NAME`->`.x`.\n"
        "3. Methods/Props: `send_keys`->`.fill(...)` (drop `.clear()`), `is_displayed()`->`.is_visible()`, `current_url`->`page.url` (property, NEVER `page.url()`), `title`->`page.title()` or `expect(page).to_have_title(re.compile(...))`, `set_window_size(w,h)`->`page.set_viewport_size({'width': w, 'height': h})`.\n"
        "4. Remove all `selenium`/`webdriver`/`By`/`WebDriverWait`/`EC`/`ActionChains`/`Select` imports and calls. Never invent locators or drop assertions.\n"
        "5. Map `WebDriverWait`/`EC` to auto-wait or `expect(...)`, `ActionChains` to `hover()`/`drag_to()`/`dblclick()`, `Select` to `select_option()`, `execute_script` to `page.evaluate(...)`. Add `# TODO(manual-review): ...` for custom lambdas or complex chains."
    )

    locators_compact = json.dumps(source_analysis.get("extracted_locators", []))
    patterns_compact = json.dumps(source_analysis.get("detected_patterns", {}))
    assertions_count = source_analysis.get("extracted_assertions_count", 0)

    user_prompt = (
        f"{_target_instructions(target_api, target_framework)}\n"
        f"Options: preserve_comments={preserve_comments}, web_first_assertions={use_web_first}, strict={strict_no_hallucination}\n"
        f"AST Facts: assertions={assertions_count}, patterns={patterns_compact}, locators={locators_compact}\n\n"
        f"Source:\n```python\n{source_code}\n```"
    )
    return system_prompt, user_prompt


def _extract_python_block(text: str) -> str:
    """Fallback extraction if the model returns markdown-fenced Python instead of JSON."""
    match = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text.strip()


def parse_llm_json_response(raw_content: str) -> dict[str, Any]:
    """Parse structured JSON from Ollama response, with resilient fallback."""
    cleaned = raw_content.strip()

    # Strip outer markdown fence if model wrapped JSON in ```json ... ```
    fence_match = re.search(r"```(?:json)?\s*\n(\{.*\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Try direct JSON parse
    for candidate in (cleaned,):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict) and "converted_code" in parsed:
                return {
                    "converted_code": str(parsed.get("converted_code", "")).strip(),
                    "conversion_summary": str(parsed.get("conversion_summary", "Conversion completed.")),
                    "unsupported_or_manual_items": parsed.get("unsupported_or_manual_items") or [],
                }
        except json.JSONDecodeError:
            pass

    # Try finding first {...} object
    brace_start = cleaned.find("{")
    brace_end = cleaned.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        try:
            parsed = json.loads(cleaned[brace_start : brace_end + 1])
            if isinstance(parsed, dict) and "converted_code" in parsed:
                return {
                    "converted_code": str(parsed.get("converted_code", "")).strip(),
                    "conversion_summary": str(parsed.get("conversion_summary", "Conversion completed.")),
                    "unsupported_or_manual_items": parsed.get("unsupported_or_manual_items") or [],
                }
        except json.JSONDecodeError:
            pass

    # Fallback: treat output as raw/fenced Python
    return {
        "converted_code": _extract_python_block(cleaned),
        "conversion_summary": "Parsed fallback Python block from model response.",
        "unsupported_or_manual_items": [],
    }


def _call_ollama_chat(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int,
    run_id: str | None = None,
    stage: str = "convert",
) -> str:
    """Invoke Ollama /api/chat and return raw assistant message content."""
    payload = {
        "model": model,
        "stream": False,
        "keep_alive": "15m",
        "format": "json",
        "options": {"temperature": 0.1, "num_predict": 1024},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    resp = requests.post(f"{base_url}/api/chat", json=payload, timeout=timeout)
    if resp.status_code == 400 and "format" in resp.text.lower():
        # Retry without format="json" if a specific model build rejects it
        payload.pop("format", None)
        resp = requests.post(f"{base_url}/api/chat", json=payload, timeout=timeout)

    resp.raise_for_status()
    data = resp.json()

    if run_id:
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        (TMP_DIR / f"{run_id}_{stage}_ollama_raw.json").write_text(
            json.dumps({"request": payload, "response": data}, indent=2),
            encoding="utf-8",
        )

    return data.get("message", {}).get("content", "")


def convert_with_ollama(
    source_code: str,
    source_analysis: dict[str, Any],
    target_api: str,
    target_framework: str,
    model: str | None = None,
    options: dict[str, Any] | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Run initial Selenium -> Playwright translation via Ollama."""
    cfg = get_ollama_settings()
    chosen_model = model or cfg["model"]
    system_prompt, user_prompt = build_conversion_prompts(
        source_code=source_code,
        source_analysis=source_analysis,
        target_api=target_api,
        target_framework=target_framework,
        options=options,
    )
    raw = _call_ollama_chat(
        base_url=cfg["base_url"],
        model=chosen_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        timeout=cfg["timeout"],
        run_id=run_id,
        stage="convert",
    )
    result = parse_llm_json_response(raw)
    result["model_used"] = chosen_model
    return result


def repair_with_ollama(
    source_code: str,
    converted_code: str,
    validation: dict[str, Any],
    target_api: str,
    target_framework: str,
    model: str | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Run one deterministic repair pass using exact validator errors."""
    cfg = get_ollama_settings()
    chosen_model = model or cfg["model"]

    system_prompt = (
        "You are fixing a Python Playwright script produced from Selenium Python.\n"
        "Respond with a single valid JSON object:\n"
        '{"converted_code": "<fixed python code>", "conversion_summary": "<what was fixed>", "unsupported_or_manual_items": []}'
    )
    user_prompt = (
        f"Fix ONLY the validation issues listed below while faithfully preserving all tests, locators, and assertions.\n\n"
        f"{_target_instructions(target_api, target_framework)}\n\n"
        f"Validation Errors/Warnings Found:\n{json.dumps(validation, indent=2)}\n\n"
        f"Original Selenium Source (for reference):\n```python\n{source_code}\n```\n\n"
        f"Current Playwright Output To Fix:\n```python\n{converted_code}\n```"
    )
    raw = _call_ollama_chat(
        base_url=cfg["base_url"],
        model=chosen_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        timeout=cfg["timeout"],
        run_id=run_id,
        stage="repair",
    )
    result = parse_llm_json_response(raw)
    result["model_used"] = chosen_model
    return result

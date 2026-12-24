# SOP: Ollama Local LLM Conversion (`tools/ollama_converter.py`)

## 1. Goal
Translate Selenium Python code into idiomatic Playwright Python code using the local Ollama REST API (`codellama:latest` by default) guided by deterministic AST facts and strict anti-hallucination rules.

## 2. Inputs
- `source_code` (`str`)
- `source_analysis` (`dict` conforming to `SourceAnalysis`)
- `target_api` (`"sync"` | `"async"`)
- `target_framework` (`"pytest-playwright"` | `"standalone"`)
- `model` (`str`, defaults to `OLLAMA_MODEL` from `.env`)
- `options` (`preserve_comments`, `use_web_first_assertions`, `strict_no_hallucination`)

## 3. Target Mode Mapping Rules
1. **`sync` + `pytest-playwright`:**
   - Import `from playwright.sync_api import Page, expect` (and `import re` if substring title/URL checks are needed).
   - Convert Selenium `driver` fixture / setup into `def test_*(page: Page):` using the built-in `pytest-playwright` `page` fixture directly. NEVER generate `@pytest.mark.parametrize('page', ...)` or `pytest.get_fixture_value`.
   - Use synchronous Playwright calls (`page.goto(...)`, `page.locator(...).click()`, `expect(...).to_be_visible()`).
   - For `assert "X" in driver.title`, emit `expect(page).to_have_title(re.compile("X"))` (NEVER `expect(page.title).to_contain(...)`).
   - For `By.NAME, "x"`, emit `page.locator("[name='x']")` (NEVER `'name=x'`).
   - For `By.XPATH, "//foo"`, preserve exact XPath `page.locator("//foo")` (NEVER convert XPath into `#foo`).
   - Include a concise 1-shot reference example in the prompt so 7B local models like `codellama` adhere strictly to Python Playwright idioms.
2. **`async` + `pytest-playwright`:**
   - Import `from playwright.async_api import Page, expect` and `import pytest`.
   - Use `async def test_*(page: Page):` (or `async_playwright` context if custom setup is needed) with `await` on all Playwright coroutines and `await expect(...).to_be_visible()`. Note: emit `# Note: requires pytest-asyncio or async pytest-playwright plugin` if async pytest tests are generated.
3. **`sync` + `standalone`:**
   - Import `from playwright.sync_api import sync_playwright, expect`.
   - Wrap execution in `with sync_playwright() as p:` -> `browser = p.chromium.launch(...)` -> `context = browser.new_context()` -> `page = context.new_page()`, preserving helper functions / test calls and closing browser cleanly.
4. **`async` + `standalone`:**
   - Import `import asyncio` and `from playwright.async_api import async_playwright, expect`.
   - Wrap execution in `async def main():` with `async with async_playwright() as p:` and `asyncio.run(main())`.

## 4. Selenium-to-Playwright Semantic Rules
- **Python snake_case ONLY:** Always use Python Playwright assertion methods (`to_be_visible()`, `to_be_hidden()`, `to_have_text()`, `to_contain_text()`, `to_have_url()`, `to_have_title()`, `to_have_value()`, `to_be_checked()`, `to_be_enabled()`, `to_be_disabled()`). NEVER use JS camelCase (`toBeVisible`, `toHaveText`).
- **Locators:** Preserve exact selector values from `SourceAnalysis.extracted_locators`:
  - `By.ID, "x"` -> `page.locator("#x")` (or `page.locator("[id='x']")` if special chars)
  - `By.CSS_SELECTOR, "x"` -> `page.locator("x")`
  - `By.XPATH, "x"` -> `page.locator("xpath=x")` or `page.locator("x")`
  - `By.NAME, "x"` -> `page.locator("[name='x']")`
  - `By.CLASS_NAME, "x"` -> `page.locator(".x")`
  - `By.LINK_TEXT, "x"` -> `page.get_by_role("link", name="x", exact=True)` or `page.locator("a", has_text="x")`
  - `By.PARTIAL_LINK_TEXT, "x"` -> `page.locator("a", has_text="x")`
  - `By.TAG_NAME, "x"` -> `page.locator("x")`
- **Waits (`WebDriverWait` / `EC`):**
  - Standard clickability/visibility -> Playwright auto-wait or `expect(locator).to_be_visible(timeout=...)`.
  - Invisibility -> `expect(locator).to_be_hidden(timeout=...)`.
  - Custom lambdas / non-trivial `EC` -> Convert best-effort with `page.wait_for_function(...)` or `expect(...)` AND add `# TODO(manual-review): verify custom wait condition`.
- **ActionChains / Select / Frames / Alerts / JS / Inputs / Page Props:**
  - `element.send_keys("x")` -> `locator.fill("x")` (or `locator.press(...)` for `Keys.*`); remove redundant `element.clear()`.
  - `element.is_displayed()` -> `locator.is_visible()`; `driver.set_window_size(w, h)` -> `page.set_viewport_size({"width": w, "height": h})`.
  - `driver.current_url` -> `page.url` (property, NOT `page.url()`); `driver.title` -> `page.title()` (method).
  - `ActionChains`: `hover()`, `drag_to()`, `click(button="right")`, `dblclick()`, `page.keyboard.press(...)`; complex multi-step chains get `# TODO(manual-review)`.
  - `Select`: `locator.select_option(...)`.
  - `switch_to.frame`: `page.frame_locator(...)`.
  - `switch_to.alert`: `page.on("dialog", ...)` + `# TODO(manual-review)` if synchronous blocking order matters.
  - `execute_script`: `page.evaluate(...)` (with argument wrapping review note if needed).

## 5. Ollama API Protocol & Output Parsing
- Endpoint: `POST {OLLAMA_BASE_URL}/api/chat` with `stream: false`, `keep_alive: "15m"`, `temperature: 0.1`, and `num_predict: 1024`.
- Keep system/user prompts compact and instruct the model to keep `conversion_summary` to one short sentence (<= 25 words) so local 7B CPU/GPU inference completes quickly without echoing rules.
- Request structured JSON response (`format: "json"` when supported, with robust fallback parser extracting fenced JSON or raw python code blocks if a model emits markdown).
- Always save raw Ollama request/response to `.tmp/` for debugging and self-annealing.

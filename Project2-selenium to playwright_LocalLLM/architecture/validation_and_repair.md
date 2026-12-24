# SOP: Playwright Validation & Repair Gate (`tools/playwright_validator.py`)

## 1. Goal
Deterministically verify every LLM-generated Playwright Python script for syntax correctness, Python Playwright API compliance, locator preservation, and assertion parity before writing final deliverables.

## 2. Validation Checks
1. **Python Syntax Gate (`ast.parse`):**
   - Must parse cleanly without `SyntaxError`.
2. **Selenium Remnant Check:**
   - Flag any remaining `import selenium`, `from selenium`, `webdriver.`, `WebDriverWait`, `ActionChains`, `expected_conditions`, `By.` references (outside comments) as lint warnings/errors (`PW001`).
3. **JS CamelCase Hallucination Check:**
   - Detect JavaScript Playwright method names mistakenly emitted in Python (e.g., `toBeVisible`, `toBeHidden`, `toHaveText`, `toContainText`, `toHaveURL`, `toHaveTitle`, `toHaveValue`, `toBeChecked`, `toBeEnabled`, `toBeDisabled`, `waitForSelector`, `waitForLoadState`, `getByRole`, `getByText`, `getByLabel`, `getByTestId`) (`PW002`).
4. **Sync/Async Consistency Check:**
   - When `target_api == "async"`: ensure `playwright.async_api` is imported, test/helper functions using Playwright are `async def`, and `await` expressions are present (`PW003`).
   - When `target_api == "sync"`: ensure `playwright.sync_api` is used and `async_playwright` is not mixed in (`PW004`).
5. **Framework Parity Check:**
   - When `target_framework == "standalone"`: ensure `sync_playwright` or `async_playwright` context manager is present (`PW005`).
   - When `target_framework == "pytest-playwright"`: ensure `test_` functions exist or page fixture pattern is preserved (`PW006`).
6. **Locator Integrity Check:**
   - Verify every literal locator string extracted in `SourceAnalysis.extracted_locators` appears in the converted code (accounting for CSS shorthand like `#id` for `By.ID, "id"` and `.cls` for `By.CLASS_NAME, "cls"`). Report any missing literal values in `missing_locators`.
7. **Assertion Parity Check:**
   - Count Python `assert` statements + Playwright `expect(...)` calls in the converted code and compare with `SourceAnalysis.extracted_assertions_count`. Flag if assertions decreased (`PW007`).
8. **CodeLlama / 7B LLM Pitfall Checks (Self-Annealed Rules):**
   - `PW008`: Flag hallucinated `pytest.get_fixture_value` or `@pytest.mark.parametrize('page', ...)` wrappers around the built-in `page` fixture.
   - `PW009`: Flag invalid Playwright Python `expect` calls: `expect(page.title)` / `expect(page.url)` / `.to_contain(` (must be `expect(page).to_have_title(...)`, `expect(page).to_have_url(...)`, or `.to_contain_text(...)`).
   - `PW010`: Flag invalid `'name=...'` / `"name=..."` selector syntax (must be `[name='...']`).
   - `PW011`: Flag leftover Selenium `.send_keys(...)` / `.clear()` calls (must be `.fill(...)` / `.press(...)`).
   - `PW012`: Flag invalid `page.url()` call (in Playwright Python `page.url` is a property, not a method).
   - `PW013`: Flag leftover Selenium `.is_displayed()` call (must be `.is_visible()` or `expect(...).to_be_visible()`).
   - `PW014`: Flag invalid `set_window_size(...)` call (must be `page.set_viewport_size({"width": w, "height": h})`).
9. **Manual Review Extraction:**
   - Collect all `# TODO(manual-review)` lines alongside any LLM-reported `unsupported_or_manual_items`.

## 3. Self-Annealing Repair Pass
- If `syntax_valid == False` OR critical lint codes (`PW001`, `PW002`, `PW003`, `PW004`, `PW005`, `PW007`, `PW008`, `PW009`, `PW010`, `PW011`, `PW012`, `PW013`, `PW014`) OR `missing_locators` are detected:
  - Trigger **1** deterministic repair call to Ollama providing the generated code + exact validation errors/missing locators/dropped assertions, asking it to fix only those issues while keeping all logic intact.
  - Re-run `playwright_validator.py`.
  - If still partial (e.g., lint warnings or `TODO(manual-review)` items remain, while syntax is valid), mark `ConversionResult.status = "partial"` so the user sees exact warnings rather than silent failure. If syntax is invalid after repair, mark `status = "error"`.

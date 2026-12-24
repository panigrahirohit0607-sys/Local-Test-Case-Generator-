# Findings — Selenium Python to Playwright Python Converter

## 1. Local Environment Discovery
- **Python:** `3.12.4`
- **Ollama:** `0.40.25` installed locally.
  - Available models: `llama3.2:latest` (2.0 GB), `llama3:latest` (4.7 GB).
- **Pre-installed Python Packages Relevant to Project:**
  - `playwright==1.54.0`
  - `pytest==8.3.5`
  - `pytest-playwright==0.8.0`
  - `selenium==4.35.0`
  - `requests==2.32.4`
  - `python-dotenv==1.2.2`
  - `jsonschema==4.25.1`
  - `Jinja2==3.1.6`
  - `asttokens==2.4.1`

## 2. Technical Research: Selenium Python -> Playwright Python
- **Hybrid AST + Local LLM Architecture:** Pure rule-based AST translators break on dynamic Selenium patterns (custom `WebDriverWait` lambdas, chained `ActionChains`, implicit driver state, `Page Object` helpers), while pure unguided LLM translation risks hallucinating locators, dropping assertions, or mixing JavaScript Playwright camelCase (`toBeVisible`) into Python (`to_be_visible`).
- **Recommended 3-Stage Pipeline:**
  1. **Deterministic AST Pre-Analyzer (`ast`):** Parses input Python code, extracts Selenium imports, `By.*` locators, `WebDriverWait` / `EC` usages, `ActionChains`, `Select`, `switch_to` calls, `time.sleep`, and assertion statements (`assert ...`, `unittest` `self.assert*`). Flags syntax errors before calling Ollama.
  2. **Local LLM Translator (Ollama REST API):** Receives the source code + structured AST summary + target mode (`sync`/`async`, `pytest-playwright`/`standalone`) + strict system rules (convert everything, preserve exact locator strings, map `WebDriverWait` to auto-wait / `expect()`, map `ActionChains` to locator/mouse/keyboard APIs, emit explicit `# TODO(manual-review): ...` comments for unconvertible custom logic).
  3. **Deterministic Post-Validator & Repair Loop:**
     - Parses output with `ast.parse` (syntax check).
     - Runs deterministic lint & Playwright-Python checks: leftover `selenium` imports/calls, accidental JS camelCase (`toBeVisible`, `toHaveText`, `toHaveURL`, etc.), async/await consistency (`async def` + `await` when `target_api == "async"`), and locator/assertion preservation checks against Stage 1 AST facts.
     - If syntax or critical lint errors occur, runs a bounded self-annealing repair pass with Ollama using the exact error trace before surfacing results.

## 3. UI & Delivery Findings
- Built-in Python `http.server` (`ThreadingHTTPServer`) + HTML/CSS/JS frontend requires zero new framework installations and can serve the UI locally, accept pasted Selenium Python code, let the user choose `sync`/`async`, `pytest-playwright`/`standalone`, model, and output directory, write the `.py` file + report into the new directory, and render the converted code, validation badges, and manual review notes in the browser.

## 4. Self-Annealing Learnings from Live `codellama:latest` Testing
- **Observed 7B Model Pitfalls:** Without concrete Python Playwright guidance, `codellama:latest` produced:
  1. Invalid `@pytest.mark.parametrize('page', [Page(context=pytest.get_fixture_value('page'))], indirect=True)` instead of `def test_x(page: Page):` (`PW008`).
  2. Invalid `expect(page.title).to_contain(...)` instead of `expect(page).to_have_title(re.compile(...))` (`PW009`).
  3. Invalid `'name=country'` CSS selector instead of `"[name='country']"` (`PW010`).
  4. Hallucinated `#footer` instead of preserving `By.XPATH` `'//footer'` (caught by AST locator integrity check).
  5. Copying literal `'Example'` from a concrete 1-shot example into `re.compile('Example')`.
- **Resolution:** Updated `architecture/ollama_conversion.md`, `architecture/validation_and_repair.md`, `tools/ollama_converter.py` (neutral placeholder 1-shot reference), and `tools/playwright_validator.py` (`PW008`–`PW010`). Live re-verification passed cleanly on the first pass (`status: "success"`, 0 warnings, 5/5 locators preserved, 2/2 assertions preserved).

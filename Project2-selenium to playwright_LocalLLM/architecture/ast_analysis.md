# SOP: AST Analysis (`tools/ast_analyzer.py`)

## 1. Goal
Deterministically parse the input Selenium Python source code using Python's built-in `ast` module before calling the local LLM, producing a `SourceAnalysis` payload (stored in `.tmp/`) that prevents hallucinations, preserves exact locators, and tracks assertion counts.

## 2. Inputs
- `source_code` (`str`): Raw Python source code submitted via UI or API.
- `run_id` (`str`, optional): Identifier for saving intermediate `.tmp/<run_id>_analysis.json`.

## 3. Logic & Extraction Rules
1. **Syntax Validation:** Call `ast.parse(source_code)`. If `SyntaxError` occurs, return `is_valid_python=False` with line/column error details and halt conversion early with a clear user error.
2. **Import Inspection:** Record all imported modules/symbols (detect `pytest`, `unittest`, `selenium`, `WebDriverWait`, `ActionChains`, `Select`, `Keys`, `By`, `expected_conditions`).
3. **Pattern Counters:**
   - `webdriver_wait_count`: `WebDriverWait(...)` calls.
   - `action_chains_count`: `ActionChains(...)` calls.
   - `select_count`: `Select(...)` calls.
   - `switch_to_count`: `*.switch_to.*` attribute chains (`frame`, `alert`, `window`, `default_content`).
   - `execute_script_count`: `*.execute_script(...)` / `execute_async_script(...)`.
   - `sleep_count`: `time.sleep(...)` calls.
4. **Locator Extraction (`extracted_locators`):**
   - Detect `find_element(By.X, "val")`, `find_elements(By.X, "val")`, tuple locators inside `expected_conditions` like `(By.ID, "login")`, and legacy `find_element_by_*("val")` calls.
   - Store `{ "strategy": ..., "value": ..., "line": ... }` for every literal string locator found.
5. **Assertion Counting (`extracted_assertions_count`):**
   - Count `ast.Assert` statements and `self.assert*` method calls (`unittest`-style).

## 4. Edge Cases & Constraints
- Dynamic locator variables (e.g., `By.XPATH, my_var`) cannot be statically resolved to a literal string; record `"strategy"` and omit or mark dynamic value so the validator does not falsely flag a missing literal.
- Intermediate file `.tmp/<run_id>_analysis.json` must never leak into the user's final output directory.

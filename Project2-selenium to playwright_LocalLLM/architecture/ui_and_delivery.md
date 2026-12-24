# SOP: Web UI, Orchestration & File Delivery (`tools/server.py`, `tools/file_writer.py`, `ui/`)

## 1. Goal
Provide a local Web UI where the user inputs Selenium Python code, selects Playwright target options and Ollama model, runs the conversion pipeline, inspects validation results, and receives both UI output and saved files in a new directory.

## 2. File Delivery (`tools/file_writer.py`)
- Create `output_dir` (and parents) automatically if it does not exist.
- Derive output filename safely from `source_filename`:
  - Sanitize to basename (prevent path traversal).
  - Ensure `.py` extension; if input is `test_login.py`, default output is `test_login_playwright.py` (or `<stem>_pw.py`).
- Write:
  1. `<output_dir>/<output_filename>` — converted Playwright Python code (only written when `converted_code` is non-empty; even on `partial` status, write the file with `# TODO(manual-review)` annotations so user can inspect/run it).
  2. `<output_dir>/<stem>_conversion_report.json` — structured `ConversionResult` metadata (validation details, missing locators, assertion counts, manual review items).
- Write all intermediate artifacts (`analysis.json`, `raw_llm_response.json`) strictly to `.tmp/`.

## 3. Web UI Features & HTTP API Routes (`tools/server.py`, `ui/`)
- **UI Capabilities:**
  - Accepts pasted Selenium Python code or a `.py` file loaded via browser FileReader, auto-populating logical filename.
  - Provides sample presets (standard `pytest` Selenium + complex `WebDriverWait`/`ActionChains`/`iframe`/`alert` suite).
  - Displays live Ollama connection status, active conversion progress indicator with a live elapsed-seconds timer and Cancel button, copy & download `.py` actions, output file/report paths, validation chips, lint warnings, and `# TODO(manual-review)` items.
- **HTTP Routes:**
  - `GET /` -> Serves `ui/index.html`
  - `GET /styles.css`, `GET /app.js` -> Serves static frontend assets
  - `GET /api/health` -> Checks Ollama connectivity and returns installed models + default config from `.env`
  - `POST /api/convert` -> Validates `ConversionRequest` against JSON schema, runs `ast_analyzer` -> `ollama_converter` -> `playwright_validator` (+ optional 1-step repair) -> `file_writer`, and returns `ConversionResult` JSON.

## 4. Edge Cases
- Empty `source_code` -> Return HTTP `400` with clear validation message.
- Unreachable Ollama or missing model -> Return structured JSON error explaining how to start Ollama / pull the model.
- Path traversal in `source_filename` -> Strip directory components and allow safe filename characters only.

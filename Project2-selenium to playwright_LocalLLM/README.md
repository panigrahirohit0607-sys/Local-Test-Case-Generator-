# Selenium Python → Playwright Python Converter (Local LLM via Ollama)

A deterministic, AST-guarded local LLM compiler that converts **Selenium Python** scripts (including `pytest` suites) into **Playwright Python** (`sync` or `async`, `pytest-playwright` fixtures or `standalone` scripts), powered by **Ollama (`codellama:latest`)**.

Built following the **B.L.A.S.T.** (Blueprint, Link, Architect, Stylize, Trigger) protocol and **A.N.T.** 3-layer architecture (`architecture/`, `tools/`, `ui/`).

---

## Key Features
- **All Target Modes:**
  - `sync` + `pytest-playwright` (`page: Page` fixture)
  - `async` + `pytest-playwright` (`async def test_*(page: Page)`)
  - `sync` + `standalone` (`with sync_playwright() as p:`)
  - `async` + `standalone` (`async with async_playwright() as p:` + `asyncio.run(...)`)
- **AST Pre-Analysis (`tools/ast_analyzer.py`):** Extracts `By.*` / legacy locators, `WebDriverWait`, `ActionChains`, `Select`, `switch_to`, `execute_script`, `time.sleep`, and assertion counts before invoking the LLM.
- **Deterministic Validation & Bounded Self-Repair (`tools/playwright_validator.py`):**
  - `ast.parse` syntax gate
  - Leftover `selenium` remnant checks (`PW001`)
  - JavaScript camelCase hallucination checks such as `toBeVisible` (`PW002`)
  - Sync/Async & framework parity (`PW003`–`PW006`)
  - Assertion parity (`PW007`) and 7B model hallucination guards (`PW008`–`PW010`)
  - Literal locator preservation check + automatic 1-pass LLM repair if critical issues are found
- **Dual Delivery (`tools/file_writer.py` & `ui/`):** Writes the converted `.py` script and `_report.json` into your chosen output directory **and** renders the converted code, validation badges, and `# TODO(manual-review)` items in the Web UI.

---

## Quick Start

### 1. Prerequisites
- Python 3.12+
- [Ollama](https://ollama.com/) running locally (`http://localhost:11434`) with `codellama:latest`:
  ```powershell
  ollama pull codellama:latest
  ```
- Install Python dependencies (if not already installed):
  ```powershell
  pip install -r requirements.txt
  ```

### 2. Configure Environment
Copy `.env.example` to `.env` (already configured by default):
```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=codellama:latest
OLLAMA_TIMEOUT_SECONDS=300
DEFAULT_OUTPUT_DIR=./converted_tests
UI_HOST=127.0.0.1
UI_PORT=8000
```

### 3. Verify Link & Launch Web UI
Run the PowerShell launcher:
```powershell
.\start_converter.ps1
```
Or run manually:
```powershell
python tools/ollama_handshake.py
python tools/server.py
```
Then open **http://127.0.0.1:8000** in your browser.

---

## Running Tests
```powershell
python -m pytest tests/ -v
```

---

## Project Structure
```text
├── gemini.md                   # Project Constitution (JSON schemas, rules, invariants)
├── architecture/               # Layer 1: Technical SOPs
├── tools/                      # Layer 3: Deterministic Python tools & HTTP server
├── ui/                         # Web UI (HTML/CSS/JS)
├── tests/                      # Unit & integration tests
├── .tmp/                       # Ephemeral AST & Ollama debug artifacts
├── start_converter.ps1         # Local Windows launcher
└── requirements.txt            # Python dependencies
```

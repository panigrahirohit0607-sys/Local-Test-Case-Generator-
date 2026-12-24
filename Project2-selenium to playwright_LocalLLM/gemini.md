# Project Constitution (`gemini.md`)

> **`gemini.md` is law.** Update this file only when a schema changes, a rule is added, or the architecture is modified.

---

## 1. Project Overview
- **Project:** Selenium Python to Playwright Python Converter (Local LLM via Ollama)
- **Protocol:** B.L.A.S.T. (Blueprint, Link, Architect, Stylize, Trigger) & A.N.T. 3-Layer Architecture
- **Status:** All B.L.A.S.T. Phases (0–5) Complete — Verified Live with `codellama:latest` & Headless UI E2E

---

## 2. Data Schemas (JSON)

### 2.1 Input Payload (`ConversionRequest`)
```json
{
  "type": "object",
  "required": ["source_code", "target_api", "target_framework", "output_dir"],
  "properties": {
    "source_code": {
      "type": "string",
      "minLength": 1,
      "description": "Raw Selenium Python source code entered via the UI."
    },
    "source_filename": {
      "type": "string",
      "default": "test_selenium.py",
      "description": "Logical filename used to derive the output filename."
    },
    "target_api": {
      "type": "string",
      "enum": ["sync", "async"],
      "default": "sync"
    },
    "target_framework": {
      "type": "string",
      "enum": ["pytest-playwright", "standalone"],
      "default": "pytest-playwright"
    },
    "output_dir": {
      "type": "string",
      "default": "./converted_tests",
      "description": "Directory path where the converted .py file and report will be written (created if missing)."
    },
    "model": {
      "type": "string",
      "description": "Ollama model name (defaults to OLLAMA_MODEL from .env)."
    },
    "options": {
      "type": "object",
      "properties": {
        "preserve_comments": { "type": "boolean", "default": true },
        "use_web_first_assertions": { "type": "boolean", "default": true },
        "strict_no_hallucination": { "type": "boolean", "default": true }
      }
    }
  }
}
```

### 2.2 Intermediate AST Analysis Payload (`SourceAnalysis`, stored in `.tmp/`)
```json
{
  "type": "object",
  "properties": {
    "is_valid_python": { "type": "boolean" },
    "syntax_errors": { "type": "array", "items": { "type": "string" } },
    "imports": { "type": "array", "items": { "type": "string" } },
    "has_pytest": { "type": "boolean" },
    "detected_patterns": {
      "type": "object",
      "properties": {
        "webdriver_wait_count": { "type": "integer" },
        "action_chains_count": { "type": "integer" },
        "select_count": { "type": "integer" },
        "switch_to_count": { "type": "integer" },
        "execute_script_count": { "type": "integer" },
        "sleep_count": { "type": "integer" }
      }
    },
    "extracted_locators": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "strategy": { "type": "string" },
          "value": { "type": "string" },
          "line": { "type": "integer" }
        }
      }
    },
    "extracted_assertions_count": { "type": "integer" }
  }
}
```

### 2.3 Output Payload (`ConversionResult`)
```json
{
  "type": "object",
  "required": ["status", "converted_code", "target_api", "target_framework", "validation"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["success", "partial", "error"]
    },
    "converted_code": { "type": "string" },
    "output_file_path": { "type": ["string", "null"] },
    "report_file_path": { "type": ["string", "null"] },
    "target_api": { "type": "string", "enum": ["sync", "async"] },
    "target_framework": { "type": "string", "enum": ["pytest-playwright", "standalone"] },
    "model_used": { "type": "string" },
    "validation": {
      "type": "object",
      "properties": {
        "syntax_valid": { "type": "boolean" },
        "syntax_error": { "type": ["string", "null"] },
        "lint_warnings": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "line": { "type": ["integer", "null"] },
              "code": { "type": "string" },
              "message": { "type": "string" }
            }
          }
        },
        "locator_integrity_passed": { "type": "boolean" },
        "missing_locators": { "type": "array", "items": { "type": "string" } },
        "assertion_count_source": { "type": "integer" },
        "assertion_count_converted": { "type": "integer" }
      }
    },
    "unsupported_or_manual_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "line": { "type": ["integer", "null"] },
          "pattern": { "type": "string" },
          "reason": { "type": "string" },
          "suggestion": { "type": "string" }
        }
      }
    },
    "conversion_summary": { "type": "string" },
    "error": { "type": ["string", "null"] }
  }
}
```

---

## 3. Behavioral Rules
- **No Guessing:** Never guess business logic, target Playwright API style, or local LLM configuration without user confirmation.
- **Data-First:** Define and confirm all Input/Output schemas in this file before building tools.
- **Golden Rule:** Update SOPs in `architecture/` before modifying corresponding tool logic in `tools/`.
- **Self-Annealing:** On any tool failure, analyze the trace, patch `tools/`, verify, and record the constraint/learning in `architecture/`.
- **Clean Separation:** Store intermediate files in `.tmp/` and secrets/endpoints in `.env`.
- **Convert Everything Faithfully:** Translate all tests, fixtures, helpers, setup/teardown, and assertions. Never silently drop assertions or test steps.
- **No Invented Locators:** Preserve exact selector strings from the Selenium source. Do not invent new selectors, URLs, or test data.
- **Explicit Handling of Complex/Unsupported Patterns:**
  - `WebDriverWait` / `expected_conditions`: Map standard waits to Playwright auto-waiting or `expect(...)` / `wait_for(...)`; flag custom lambdas or complex conditions with `# TODO(manual-review)` if non-trivial.
  - `ActionChains`: Map standard actions (`move_to_element`, `drag_and_drop`, `context_click`, `double_click`, `send_keys`) to Playwright locator/mouse/keyboard APIs; flag complex multi-step chains with `# TODO(manual-review)` if partial.
  - `execute_script`, custom browser options/capabilities, or OS-level dialogs: Convert (`page.evaluate(...)`) or annotate clearly with `# TODO(manual-review)` in code and in `unsupported_or_manual_items`.
- **Syntax & Lint Validation Gate:** Every generated Playwright script must pass `ast.parse` and deterministic Python-Playwright checks (no leftover `selenium` imports/calls, no JS camelCase `expect` methods, async/await parity when `async` is selected).

---

## 4. Architectural Invariants (A.N.T. 3-Layer Architecture)
1. **Layer 1 — Architecture (`architecture/`):** Technical SOPs in Markdown defining goals, inputs, tool logic, and edge cases.
2. **Layer 2 — Navigation:** Decision/routing layer coordinating SOPs and Tools (and serving the Web UI API routes).
3. **Layer 3 — Tools (`tools/`):** Deterministic, atomic, testable Python scripts:
   - `tools/ollama_handshake.py` (Phase 2 link verification)
   - `tools/ast_analyzer.py` (Selenium Python AST extraction & pre-check)
   - `tools/ollama_converter.py` (Ollama client, prompt builder, structured JSON response parser)
   - `tools/playwright_validator.py` (AST syntax, lint, locator/assertion integrity, JS-vs-Python Playwright checks)
   - `tools/file_writer.py` (Writes output `.py` + conversion report into target directory and intermediates to `.tmp/`)
   - `tools/converter_pipeline.py` (Layer 2/3 orchestrator coordinating analysis, conversion, validation/repair, and delivery)
   - `tools/server.py` (Local Web UI + HTTP API orchestrating the pipeline)

---

## 5. Maintenance Log
- **2026-12-25:** Constitution initialized during Protocol 0.
- **2026-12-25:** Phase 1 JSON Data Schemas, behavioral rules, and A.N.T. tool map drafted from user Discovery answers.
- **2026-12-25:** Phase 2/3 started: configured `.env` for Ollama (`codellama:latest`), authored `architecture/*.md` SOPs, and implemented `tools/*` + `ui/*`.
- **2026-12-25:** Phase 2/3 verified: `codellama:latest` pulled & handshake passed (`OLLAMA_LINK_OK`), self-annealed `PW008`–`PW010` lint gates and prompt placeholders from live `codellama` runs, 10/10 tests passing, live E2E conversion passing (`status: "success"`).
- **2026-12-25:** Phase 4/5 complete: Stylized UI (`Upload .py`, `Clear`, `Download .py`, loading spinner), self-annealed `PW011`–`PW012` (`send_keys`, `page.url()`), set `OLLAMA_TIMEOUT_SECONDS=300`, added `requirements.txt`, `.gitignore`, `start_converter.ps1`, `README.md`. Final test suite: 11/11 passed; live headless Chromium UI + `codellama:latest` E2E verification passed (`0` console errors, `SUCCESS`).

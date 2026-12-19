# SOP: Deterministic Local Test Case Generation

**Layer:** 1 — Architecture  
**Golden Rule:** Update this SOP before modifying Navigation or Tools logic.

---

## 1. Goal
Transform raw user requirements (user stories, feature descriptions, acceptance criteria, API specs, or UI flows) into a schema-validated `TestCaseSuite` using a stored prompt template and local Ollama inference (`llama3.2` by default).

---

## 2. Inputs & Configuration
- **Configuration (`.env`):**
  - `OLLAMA_BASE_URL` (default: `http://localhost:11434`)
  - `OLLAMA_MODEL` (default: `llama3.2`)
  - `OLLAMA_TIMEOUT_SECONDS` (default: `120`)
- **Runtime Request (`POST /api/generate`):**
  - `user_input` (`str`, required, non-empty after stripping whitespace)
  - `model` (`str`, optional, defaults to `OLLAMA_MODEL`)
  - `history` (`list[dict]`, optional prior chat turns for conversational context)

---

## 3. Execution Pipeline
1. **Input Validation:** Reject empty or whitespace-only `user_input` immediately with a deterministic validation error (never invoke the LLM on empty input).
2. **Template Rendering (`tools/template_loader.py`):**
   - Load `architecture/templates/testcase_template.md`.
   - Verify the template contains the `{{USER_INPUT}}` placeholder.
   - Inject `user_input` cleanly.
3. **LLM Inference (`tools/ollama_client.py`):**
   - Call `POST {OLLAMA_BASE_URL}/api/chat` with `stream: false`, `format: "json"`, and low `temperature` (`0.2`) for repeatability.
   - Include bounded prior conversation turns (if provided) plus the rendered template user message.
4. **Schema Validation & Self-Healing (`tools/schema_validator.py` + `navigation/chat_orchestrator.py`):**
   - Strip accidental markdown code fences (` ```json ... ``` `) if present.
   - Parse JSON and normalize minor structural variants (e.g., coerce single-string `preconditions`/`steps` into single-element lists; backfill sequential `TC-001` IDs if missing; normalize `type`/`priority` casing).
   - Validate against the `TestCaseSuite` JSON Schema defined in `gemini.md`.
   - **Self-Healing Retry:** If JSON parsing or schema validation fails, append a repair message containing the exact `SchemaValidationError` details and re-query Ollama up to `max_retries` (default `2`, so up to `3` total attempts).
5. **Intermediate Tracing (`.tmp/`):**
   - Persist the latest generation trace (request metadata, attempts, validation outcome) to `.tmp/last_generation_trace.json` for deterministic debugging.
6. **Formatting & Delivery (`tools/exporter.py`):**
   - Render a clean Markdown view (`feature_summary`, `assumptions`, and a structured test case summary + details) alongside the validated JSON payload.

---

## 4. Edge Cases & Failure Modes
- **Ollama Offline / Unreachable:** Return `status: "error"` with clear remediation (`Start Ollama at http://localhost:11434`).
- **Model Not Found:** Return `status: "error"` instructing the user to run `ollama pull <model>` or select an installed model from `/api/health`.
- **Malformed JSON After Retries:** Return `status: "error"` with `attempts` count and the final validation error message; never return unvalidated garbage as success.
- **Template Missing Placeholder:** Fail fast with `TemplateError` before calling Ollama.

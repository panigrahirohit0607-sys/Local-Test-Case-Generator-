# Project Constitution (`gemini.md`)

> **Identity:** System Pilot — deterministic, self-healing automation following **B.L.A.S.T.** (Blueprint, Link, Architect, Stylize, Trigger) and the **A.N.T.** 3-layer architecture.

---

## 1. Behavioral Rules
1. **North Star Compliance:** Generate structured test cases from user chat input combined with a proper prompt template stored in code, using the local Ollama API (default model: `llama3.2`).
2. **Reliability Over Speed:** Never guess at business logic. If the user prompt/requirement is empty or invalid, return a clear validation message rather than calling the LLM blindly.
3. **Protocol 0 Gate:** Strictly NO scripts in `tools/` or application code may be written until:
   - Discovery Questions are answered *(Done)*
   - Data Schemas are defined in this file (`gemini.md`) *(Defined below — pending Blueprint approval)*
   - `task_plan.md` has an approved Blueprint *(Pending user approval)*
4. **Self-Healing Determinism:** LLM responses are wrapped in deterministic JSON schema enforcement, validation, and bounded retry/repair (up to 2 retries) with clear fallback/error surfacing in the chat UI.
5. **Local-First Execution:** All inference runs locally via Ollama (`http://localhost:11434/api/chat`) with zero cloud LLM calls.
6. **Template-First Design:** The test case generation template lives in versioned code (`architecture/templates/testcase_template.md`), not hardcoded inside UI or HTTP client logic.

---

## 2. Architectural Invariants (A.N.T. 3-Layer Architecture)
- **Layer 1 — Architecture (`architecture/`):** SOPs (`testcase_generation_sop.md`) and versioned prompt templates (`templates/testcase_template.md`). Defines the exact rules and output expectations.
- **Layer 2 — Navigation (`navigation/`):** Orchestrator (`chat_orchestrator.py`) and HTTP server (`server.py`) connecting the Chat UI, template loader, Ollama tool, schema validator, and exporter.
- **Layer 3 — Tools (`tools/`):** Atomic, deterministic, single-purpose Python modules:
  - `ollama_client.py` — Ollama `/api/tags` & `/api/chat` client with timeout & error handling
  - `template_loader.py` — Loads & renders the stored prompt template from `architecture/templates/`
  - `schema_validator.py` — Validates and repairs/normalizes LLM JSON output against the Output Schema
  - `exporter.py` — Converts validated test cases to Markdown / CSV / JSON
- **UI Layer (`ui/`):** Local browser Chat UI (`index.html`, `styles.css`, `app.js`) displaying conversation history, structured test case cards/table, model selector, and export buttons.

---

## 3. Data Schemas

### 3.1 Chat Generation Request Schema (`POST /api/generate`)
```json
{
  "user_input": "string (required, non-empty) — requirement, user story, feature, or scenario entered in chat",
  "model": "string (optional, default: 'llama3.2') — Ollama model tag",
  "history": [
    {
      "role": "user | assistant",
      "content": "string"
    }
  ]
}
```

### 3.2 Prompt Template Contract (`architecture/templates/testcase_template.md`)
- Must instruct the LLM to act as a Senior QA Engineer.
- Must inject `{{USER_INPUT}}` cleanly without prompt-injection ambiguity.
- Must require strict JSON output matching `TestCaseSuite` schema (Section 3.3).

### 3.3 TestCaseSuite Output Schema (Validated Deterministic Payload)
```json
{
  "feature_summary": "string — concise summary of the requirement under test",
  "assumptions": ["string — explicit assumptions made if requirements were brief"],
  "test_cases": [
    {
      "id": "TC-001",
      "title": "string — concise test case title",
      "type": "Functional | Negative | Edge Case | Boundary | Security | UI",
      "priority": "High | Medium | Low",
      "preconditions": ["string"],
      "steps": ["string"],
      "test_data": "string",
      "expected_result": "string"
    }
  ]
}
```

### 3.4 Chat API Response Schema
```json
{
  "status": "ok | error",
  "model_used": "string",
  "attempts": 1,
  "data": "TestCaseSuite | null",
  "markdown_view": "string — formatted Markdown rendering for chat bubble",
  "error": "string | null"
}
```

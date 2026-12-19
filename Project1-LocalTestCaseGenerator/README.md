# Local LLM TestCase Generator (Ollama)

A deterministic, self-healing **Local LLM Test Case Generator** built with the **B.L.A.S.T.** (*Blueprint, Link, Architect, Stylize, Trigger*) protocol and the **A.N.T.** 3-Layer Architecture, powered by local **Ollama** (`llama3.2`).

---

## How the Project Works

### 1. A.N.T. 3-Layer Architecture

```mermaid
flowchart TD
    subgraph UI["UI Layer (ui/)"]
        WebUI["Browser Chat UI (index.html, styles.css, app.js)"]
    end

    subgraph L2["Layer 2: Navigation (navigation/)"]
        Server["server.py (HTTP Server & API Routes)"]
        Orch["chat_orchestrator.py (Routing & Self-Healing Retries)"]
    end

    subgraph L1["Layer 1: Architecture (architecture/)"]
        SOP["testcase_generation_sop.md (Rules & Edge Cases)"]
        Tpl["templates/testcase_template.md (Stored QA Prompt)"]
    end

    subgraph L3["Layer 3: Tools (tools/)"]
        TplLoader["template_loader.py"]
        OllamaCli["ollama_client.py"]
        Validator["schema_validator.py"]
        Exporter["exporter.py"]
        LinkCheck["link_ollama.py"]
    end

    subgraph Ext["Local Runtime"]
        Env[".env Configuration"]
        Tmp[".tmp/ Traces & Handshake Logs"]
        Ollama["Ollama API (http://localhost:11434 · llama3.2)"]
    end

    WebUI -->|"HTTP JSON"| Server
    Server --> Orch
    Orch --> TplLoader
    TplLoader --> Tpl
    Orch --> OllamaCli
    OllamaCli --> Env
    OllamaCli --> Ollama
    Orch --> Validator
    Orch --> Exporter
    Orch --> Tmp
    LinkCheck --> Ollama
    LinkCheck --> Tmp
    SOP -.->|"Governs"| Orch
```

### 2. End-to-End Request & Self-Healing Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as User (Chat UI)
    participant API as navigation/server.py
    participant Orch as navigation/chat_orchestrator.py
    participant Tpl as tools/template_loader.py
    participant LLM as Ollama (llama3.2)
    participant Val as tools/schema_validator.py
    participant Exp as tools/exporter.py

    User->>API: POST /api/generate (user_input, model, history)
    API->>Orch: generate_test_cases(...)
    Orch->>Tpl: render_template(user_input)
    Tpl-->>Orch: Prompt with {{USER_INPUT}} injected

    loop Attempt 1 to 3 (max_retries = 2)
        Orch->>LLM: POST /api/chat (format="json", temperature=0.2)
        LLM-->>Orch: Raw JSON response
        Orch->>Val: validate_and_parse(raw_content)
        alt Valid TestCaseSuite
            Val-->>Orch: Normalized & validated JSON
        else SchemaValidationError
            Val-->>Orch: Exact field/syntax error
            Note over Orch,LLM: Appends repair prompt with validation error and retries
        end
    end

    Orch->>Exp: to_markdown(validated_suite)
    Exp-->>Orch: Formatted Markdown view
    Orch-->>API: Chat API response + .tmp/last_generation_trace.json
    API-->>User: Render Cards / Table / JSON + CSV/Markdown downloads
```

---

## Project Structure

| Layer / Folder | Files | Responsibility |
|---|---|---|
| **Architecture** | `architecture/testcase_generation_sop.md`, `architecture/templates/testcase_template.md` | SOP rules and versioned QA prompt template stored in code |
| **Navigation** | `navigation/chat_orchestrator.py`, `navigation/server.py` | Request orchestration, bounded self-healing retries, static UI & REST API serving |
| **Tools** | `tools/template_loader.py`, `tools/ollama_client.py`, `tools/schema_validator.py`, `tools/exporter.py`, `tools/link_ollama.py` | Atomic, testable Python modules for templates, Ollama HTTP calls, strict JSON Schema validation, exports, and Phase 2 link checks |
| **UI** | `ui/index.html`, `ui/styles.css`, `ui/app.js` | Dark-theme Chat UI with health pill, model selector, template modal, Cards/Table/JSON switcher, and CSV/JSON/Markdown exports |
| **Tests** | `tests/test_pipeline.py` | Unit and HTTP integration tests for template rendering, schema normalization/validation, retry recovery, exporters, and server routes |
| **Memory & Rules** | `BLAST.md`, `gemini.md`, `task_plan.md`, `findings.md`, `progress.md` | B.L.A.S.T. protocol, Project Constitution & schemas, phase checklists, and execution logs |

---

## API Endpoints

| Method & Path | Purpose |
|---|---|
| `GET /` | Serves the Chat UI (`ui/index.html`) |
| `GET /api/health` | Checks Ollama connectivity and returns installed local models |
| `GET /api/template` | Returns the stored prompt template (`architecture/templates/testcase_template.md`) |
| `POST /api/generate` | Generates schema-validated test cases from `user_input` using Ollama |
| `POST /api/export` | Exports a `TestCaseSuite` payload as `csv`, `markdown`, or `json` |

---

## Quickstart

1. **Configure environment (optional — defaults work out of the box):**
   Copy `.env.example` to `.env` if needed:
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Ensure Ollama is running and `llama3.2` is installed:**
   ```powershell
   ollama pull llama3.2
   python tools/link_ollama.py
   ```
3. **Start the Chat UI server:**
   ```powershell
   python -m navigation.server
   ```
4. **Open in your browser:**
   Navigate to `http://127.0.0.1:8000`, enter a feature requirement or click a sample chip, and generate test cases.

---

## Running Tests

```powershell
python -m pytest tests/ -v
```

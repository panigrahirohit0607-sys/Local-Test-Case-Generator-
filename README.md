# AI Testing Blueprint Projects

A collection of deterministic, local-first AI testing automation projects built using the **B.L.A.S.T.** (*Blueprint, Link, Architect, Stylize, Trigger*) protocol and the **A.N.T.** 3-layer architecture.

## Projects

| Project | Description | Stack |
|---|---|---|
| [`Project1-LocalTestCaseGenerator`](./Project1-LocalTestCaseGenerator/README.md) | Local LLM Test Case Generator with a browser Chat UI, stored QA prompt template, strict JSON schema validation, self-healing retries, and CSV/JSON/Markdown exports | Python 3.12, Ollama (`llama3.2`), Vanilla HTML/CSS/JS |

---

## How Project 1 Works

```mermaid
flowchart LR
    User["User (Browser Chat UI)"] -->|"POST /api/generate"| Server["Navigation: server.py"]
    Server --> Orch["Navigation: chat_orchestrator.py"]
    Orch -->|"Load & inject {{USER_INPUT}}"| Loader["Tools: template_loader.py"]
    Loader -->|"Reads"| Template["Architecture: testcase_template.md"]
    Orch -->|"POST /api/chat (JSON mode)"| Client["Tools: ollama_client.py"]
    Client -->|"Local inference"| Ollama["Local Ollama (llama3.2)"]
    Ollama -->|"Raw response"| Client
    Client --> Orch
    Orch -->|"Parse & validate"| Validator["Tools: schema_validator.py"]
    Validator -->|"Validation error? Repair retry <= 2"| Orch
    Validator -->|"Valid TestCaseSuite"| Exporter["Tools: exporter.py"]
    Orch -->|"Write trace"| Trace[".tmp/last_generation_trace.json"]
    Exporter -->|"Markdown + JSON + CSV"| Server
    Server -->|"Rendered Cards / Table / Exports"| User
```

See [`Project1-LocalTestCaseGenerator/README.md`](./Project1-LocalTestCaseGenerator/README.md) for full setup, sequence flow, API endpoints, and test instructions.

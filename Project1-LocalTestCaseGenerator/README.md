# Local LLM TestCase Generator (Ollama)

Deterministic, self-healing local test case generator built with the **B.L.A.S.T.** protocol and **A.N.T. 3-Layer Architecture**, powered by **Ollama** (`llama3.2`).

## Architecture
- `architecture/` — SOP (`testcase_generation_sop.md`) and stored prompt template (`templates/testcase_template.md`)
- `navigation/` — Chat orchestrator (`chat_orchestrator.py`) and local HTTP server (`server.py`)
- `tools/` — Atomic Python tools (`ollama_client.py`, `template_loader.py`, `schema_validator.py`, `exporter.py`, `link_ollama.py`)
- `ui/` — Browser Chat UI (`index.html`, `styles.css`, `app.js`)
- `tests/` — Automated unit and server integration tests (`test_pipeline.py`)

## Quickstart
1. Ensure Ollama is running and `llama3.2` is pulled:
   ```powershell
   ollama pull llama3.2
   python tools/link_ollama.py
   ```
2. Start the local Chat UI server:
   ```powershell
   python -m navigation.server
   ```
3. Open `http://127.0.0.1:8000` in your browser.

## Run Tests
```powershell
python -m pytest tests/ -v
```

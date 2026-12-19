# Task Plan — Local LLM Test Case Generator (Ollama)

**Protocol:** B.L.A.S.T. (Blueprint, Link, Architect, Stylize, Trigger) & A.N.T. 3-Layer Architecture  
**Status:** Phase 4 (Stylize) Complete — Live Chat UI Ready for User Feedback at http://127.0.0.1:8000

---

## Phase 0: Protocol 0 — Initialization
- [x] Read `BLAST.md` and adopt System Pilot rules
- [x] Create Project Memory files (`task_plan.md`, `findings.md`, `progress.md`)
- [x] Create Project Constitution (`gemini.md`)
- [x] Inspect local runtime environment (Ollama `0.40.16`, Python `3.12.4`, Node `v20.14.0`)
- [x] Receive Discovery answers (North Star, Ollama, NA source of truth, Chat UI, `llama3.2`)
- [x] Define Data Schemas and A.N.T. invariants in `gemini.md`
- [x] **Blueprint Approval Gate:** User instructed Phase 2 execution (`BLAST.md`) — proceed to Link verification while awaiting custom prompt details

---

## Phase 1: B — Blueprint (Design & Architecture)
- [x] Define Chat Request, Template Contract, and `TestCaseSuite` Output Schema in `gemini.md`
- [x] Design A.N.T. 3-layer directory structure (`architecture/`, `navigation/`, `tools/`, `ui/`, `tests/`)
- [ ] Confirm stored prompt template (`architecture/templates/testcase_template.md`) once user shares details

---

## Phase 2: L — Link (Connectivity & Model Verification)
- [x] Create `.env` / `.env.example` and `.tmp/` workspace
- [x] Build `tools/link_ollama.py` minimal handshake script
- [x] Verify Ollama API (`/api/tags` + `/api/chat` JSON handshake succeeded with `llama3:latest`)
- [x] Pull target model `llama3.2` (`ollama pull llama3.2`) and verify handshake with `llama3.2` (exit code 0)

---

## Phase 3: A — Architect (A.N.T. 3-Layer Implementation)
- [x] **Architecture (`architecture/`):** Create `testcase_generation_sop.md` and `templates/testcase_template.md`
- [x] **Tools (`tools/`):** Implement `ollama_client.py`, `template_loader.py`, `schema_validator.py`, `exporter.py`
- [x] **Navigation (`navigation/`):** Implement `chat_orchestrator.py` (with self-healing validation retry loop) and `server.py` (HTTP server)
- [x] **Verification:** Run `pytest` (10/10 passed) and live `llama3.2` end-to-end smoke test (4 test cases in 1 attempt)

---

## Phase 4: S — Stylize (Chat UI & Export Experience)
- [x] Build `ui/index.html`, `ui/styles.css`, `ui/app.js`
- [x] Render chat messages, structured test case Cards/Table/JSON tabs, Template modal, model selector, and Markdown/CSV/JSON exports
- [x] Verify UI asset serving (`pytest` 10/10 passed) and live `/api/generate` + `/api/export` endpoints against `llama3.2:latest`
- [ ] Collect user UI feedback (note: browser subagent could not attach due to missing `chrome_devtools` MCP in session; live server running at `http://127.0.0.1:8000`)

---

## Phase 5: T — Trigger (Verification & Self-Healing Tests)
- [ ] Run automated unit tests (`pytest`) for template loading, schema validation, retry/repair logic, and exporters
- [ ] Run live end-to-end test against local Ollama (`llama3.2`)
- [ ] Verify Chat UI in browser (submit prompt -> render test cases -> export CSV/JSON)
- [ ] Update `progress.md` and create Walkthrough artifact

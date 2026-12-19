# Findings — Research, Discoveries, and Constraints

## Project Goal
Build a local LLM Test Case Generator powered by Ollama following the B.L.A.S.T. protocol and A.N.T. 3-layer architecture defined in `BLAST.md`.

---

## Environment Discoveries (Observed)
- **OS:** Windows
- **Workspace:** `d:\Study\AI Testing_TTA\AT_testing_Blueprint\Project1-LocalTestCaseGenerator`
- **Ollama CLI:** `0.40.16` installed and available in `PATH`
- **Ollama API:** Reachable at `http://localhost:11434` (`/api/tags` responded successfully)
- **Available Local Models:**
  - `llama3.2:latest` (2.0 GB — pulled and verified in Phase 2)
  - `llama3:latest` (ID: `365c0bd3c000`, Size: `4.7 GB`)
- **Python:** `3.12.4` installed
- **Node.js:** `v20.14.0` installed

---

## Constraints & Rules (from `BLAST.md`)
1. **Reliability over speed:** Never guess at business logic.
2. **Protocol 0 Halt Rule:** No scripts may be written in `tools/` until:
   - Discovery Questions are answered
   - Data Schema is defined in `gemini.md`
   - `task_plan.md` has an approved Blueprint
3. **Note on filename typo in `BLAST.md`:** Line 12 references `gemini.nd` while Line 18 references `gemini.md`. Created `gemini.md` as the canonical Project Constitution.

---

## Discovery Answers (Confirmed by User)
- **North Star:** Local LLM Test Case Generator based on User input with a proper Template stored in our code, powered by the Ollama API (target model: `llama3.2`).
- **Integrations:** Ollama (`http://localhost:11434`).
- **Source of Truth:** NA (no external source of truth; user chat input + stored prompt template in code).
- **Delivery Payload:** A **UI chat** where the user enters input and Ollama generates the test cases.
- **Behavioral Rules:** User enters an input; based on that input, the system generates test case output using the local LLM in Ollama with the stored template.

---

## Gaps / Action Items Identified
- **Model Availability (Resolved):** `llama3.2` (`llama3.2:latest`) was pulled and verified via `tools/link_ollama.py` (`exit code 0`). Both `llama3.2:latest` and `llama3:latest` are available locally.
- **Prompt Template:** User indicated earlier they may share a specific prompt; until shared, a structured QA test case template will be stored in `architecture/templates/testcase_template.md` (and easily editable) as part of the Blueprint.

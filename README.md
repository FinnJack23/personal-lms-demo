# Personal LMS

[![CI](https://github.com/FinnJack23/personal-lms-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/FinnJack23/personal-lms-demo/actions/workflows/ci.yml)

![Personal LMS two-surface Learner HCI & AI Orchestrator Console preview](docs/assets/preview-desktop.png)


**Local-first, neurodiversity-aware learning workspace and AI-orchestrated study engine.**

Personal LMS separates the **learner experience** from the **AI orchestration internals**:

1. **Learner Study Workspace (Default UI):** A calm, distraction-free Human-Centered Interface (HCI) tailored for technical learners (starting with CCNA 200-301 Objective 2.2 — 802.1Q Trunking & Native VLANs). Learners read concise lessons, answer focused one-question-at-a-time practice items, troubleshoot a simulated Cisco switch link (`LAB-SW1` ↔ `LAB-SW2`), and export study checklists or Quizlet flashcards — with **zero framework jargon and zero visible profiling**.
2. **AI Orchestrator Console (Separate Admin View):** Accessible via the top-right **Orchestrator Console** button for instructors, system architects, and portfolio reviewers. Exposes the silent learner profile growing in real time, cognitive-load pacing signals, the live **Tutor / Personal Coach Modality Decision Engine** (CLI Simulation, Grounded PDF Excerpt, Short Concept Video Reset, CML Base Lab, CML Fault-Injection Hunt, or Zero-Judgment Hold), exact basis-point claim grounding `G(c)`, source quarantine readiness, and the fail-closed `DeterministicRouter` policy playground.

> **Architectural Boundary (`ADR-0008`):** `Trellis` (Caretaker / Tender governance roles) is an independent system outside this repository. Personal LMS implements its own specialist roles (**Grounded Tutor**, **Librarian**, **Drill Master**, **Lab Coach**, **Personal Coach**, and report-only **LMS Watcher**), while deterministic Python services retain final authority over grading, canonical lab hashing, and routing policy.

---

## Key Engineering Highlights

- **Neurodiversity & ADHD-Aware Pacing:** Tracks cognitive friction silently (e.g., consecutive misses or learner-requested breathers) and shifts to a zero-judgment pause or low-friction modality switch without penalizing or shaming the learner.
- **Shared RAG Knowledge Plane (Tutor + Personal Coach):** Only curator-approved sources pass the Librarian readiness gate into the trusted corpus, keeping durable knowledge portable in Markdown/Obsidian while derived retrieval indexes remain rebuildable.
- **Exact Integer Basis-Point Grounding `G(c)`:** `ClaimEvidencePolicy.recompute_score()` computes claim confidence across 5 factors using pure integer basis-point math (zero floating-point drift) and fails closed on material contradictions.
- **Clean-Room CLI Simulation & SHA-256 Verification:** Deterministic `trunk-cli-v1` state machine blocks shell escapes, pipes, and path traversal while verifying canonical switch state against exact SHA-256 invariants.
- **Least-Cost, Privacy-Gated Model Routing:** `DeterministicRouter` enforces `Tier 0 Deterministic` → `Tier 1 Local (Ollama)` → `Tier 2 Hosted` escalation with fail-closed `restricted_local_only` privacy ceilings and strict USD budget/approval gates.
- **Stateless, Zero-PII Cloud Run Demo Container:** Runs as non-root `uid=10001` on `0.0.0.0:$PORT`, enforces per-visitor `HttpOnly` cookie session isolation (bounded in-memory LRU/TTL store), strict CSP (`style-src 'self'`, `script-src 'self'`), `Cache-Control: no-store`, and `$0` external LLM spend (`~42 MiB` runtime RAM).

---

## Documentation Map

| Document | Audience | Contents |
|---|---|---|
| [`README.md`](README.md) | Learners, recruiters, developers | Product overview, quickstart, execution modes, and boundaries |
| [`docs/TECHNICAL_SPEC.md`](docs/TECHNICAL_SPEC.md) | Architects, AI orchestrator designers, technical reviewers | Domain ontology, end-to-end workflows, formal decision trees, entity-to-function matrix, data schemas, and security/runtime spec |
| [`packs/study_workflows/HARVEST_MANIFEST.json`](packs/study_workflows/HARVEST_MANIFEST.json) | Maintainers | Sanitized provenance for study templates harvested from `personal-lms-command-center` |

---

## Quickstart

### Run the Web Workspace Locally

```bash
uv sync --extra web
uv run personal-lms-web-demo
```

Then open `http://127.0.0.1:8080`.

- Default view opens directly into the **Learner Study Workspace**.
- Click **Orchestrator Console** (top-right) to inspect silent learner profile growth, tutor modality routing, claim grounding `G(c)`, and the `DeterministicRouter` playground.

### Run as a Cloud Run–Ready Container

```bash
docker build -t personal-lms-demo:0.2.0-cloudrun .
docker run --rm -p 127.0.0.1:8080:8080 -e PORT=8080 --memory=256m --cpus=0.5 personal-lms-demo:0.2.0-cloudrun
```

Health check endpoint: `GET /healthz` (`200 OK`, reports `tier0_deterministic_offline` and `live_external_llm: false`).

### Run the Build Week Grounded Tutor Vertical Slice

```bash
uv sync
uv run personal-lms build-week-demo
```

Runs the standalone SQLite-backed grounded micro-lesson vertical slice on `http://127.0.0.1:8000` (offline simulated mode by default).

### Run Verification & Tests

```bash
uv run ruff check src tests
uv run mypy src
uv run pytest -q
```

---

## Execution Mode Transparency

| Capability | Cloud Run Public Demo | Full Local Workstation Mode |
|---|---|---|
| Lessons, Practice Grading, `G(c)` Grounding | **Live Deterministic (Tier 0)** | Live Deterministic (Tier 0) |
| Silent Learner Profile & Modality Decision Engine | **Live Deterministic (Tier 0)** | Live Deterministic + RAG/Ollama |
| Clean-Room Switch CLI (`LAB-SW1` / `LAB-SW2`) | **Simulated (`trunk-cli-v1`)** | Simulated + Planned CML-MCP Integration (P01) |
| Reference PDF / Concept Video Offers | **Simulated Orchestrator Offers** | Curated RAG Corpus + Local Media Catalog |
| CML Base Lab & CML Fault-Injection Hunt | **Planned Hook (P01 `cml-mcp-demo`)** | Local / Controlled CML Topology Orchestration |
| Hosted Frontier LLM / Local Ollama Calls | **Disabled (`$0` API Spend)** | Local Qwen/Ollama Default + Budget-Gated Escalation |

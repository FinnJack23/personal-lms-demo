# Personal LMS — Formal Technical Design Specification

**Version:** `0.3.0-spec` (Aligned with `release/personal-lms-demo` / `v0.2.0-cloudrun`)  
**Status:** Authoritative Application Design Baseline  
**Scope:** Two-Surface Learner HCI + AI Orchestrator Architecture, Domain Ontology, Operational Workflows, Formal Decision Trees, Entity-to-Function Matrix, and Data Schemas.

---

## 1. Architectural Philosophy & Two-Surface HCI Boundary

Personal LMS enforces a strict separation between **what the learner experiences** and **what the AI orchestrator observes and computes**:

1. **Learner Surface (Human-Centered Interface):**
   - Designed for a technical learner (e.g., CCNA 200-301 candidate) who understands networking concepts (`802.1Q`, `native VLAN`, `show interfaces trunk`) and only cares about clear lessons, focused one-at-a-time questions, honest right/wrong explanations, and hands-on CLI troubleshooting.
   - **Invariant:** No framework jargon (`ADR-0008`, `G(c)`, `Tier 0`, `DeterministicRouter`), no internal misconception tags, no session telemetry IDs, and **no visible learner profiling** appear on learner screens.
   - **Neurodiversity & ADHD Pacing Principle:** Making a learner self-conscious that an AI is profiling their aptitude or attention triggers cognitive friction and anxiety. When cognitive function dims (consecutive misses or learner-requested breather), the system places drills on hold or switches modality cleanly with **zero judgment** and zero score shaming.

2. **AI Orchestrator Console (Admin / Architect / Reviewer Surface):**
   - Purpose-built control plane for the **AI Orchestrator**, instructors, and technical reviewers.
   - Exposes the silently evolving Learner Profile, cognitive-function telemetry, live Tutor/Coach modality decisions (CLI Sim, PDF Excerpt, Video Reset, CML Base Lab, CML Fault Hunt, Zero-Judgment Hold), Librarian Source Readiness quarantine, exact basis-point Claim Grounding `G(c)`, and the fail-closed `DeterministicRouter` policy playground.

3. **Governance Separation (`ADR-0008`):**
   - `Trellis` (Caretaker / Tender) is an independent external system and is intentionally excluded from Personal LMS authority paths.
   - Deterministic Python services own grading, canonical lab state hashing, source readiness gating, and model routing enforcement; AI specialists advise and instruct within bounded authority.

---

## 2. Domain Ontology

### 2.1 Concept Taxonomy & Semantic Relationships

```mermaid
erDiagram
    KNOWLEDGE_SCOPE ||--o{ LEARNING_TRACK : organizes
    LEARNING_TRACK ||--o{ OBJECTIVE_PACK : contains
    OBJECTIVE_PACK ||--o{ APPROVED_CLAIM : grounds
    OBJECTIVE_PACK ||--o{ ASSESSMENT_ITEM : evaluates
    OBJECTIVE_PACK ||--o{ LAB_SCENARIO : practices
    SOURCE_RECORD ||--o{ CLAIM_SUPPORT : backs
    APPROVED_CLAIM ||--o{ CLAIM_SUPPORT : scored_by
    APPROVED_CLAIM }o--o{ ASSESSMENT_ITEM : justifies
    ASSESSMENT_ITEM }o--o{ MISCONCEPTION_TAG : diagnoses
    VISITOR_SESSION ||--|| LEARNER_PROFILE : maintains_silently
    VISITOR_SESSION ||--|| COGNITIVE_STATE : monitors
    VISITOR_SESSION ||--|| LAB_STATE : isolates
    LEARNER_PROFILE ||--o{ MODALITY_DECISION : informs
    COGNITIVE_STATE ||--o{ MODALITY_DECISION : gates
    RAG_CORPUS ||--o{ SOURCE_RECORD : indexes_approved_only
```

### 2.2 Core Ontological Classes

| Concept Class | Definition | Authoritative Owner | Persistence Boundary |
|---|---|---|---|
| `KnowledgeScope` | Top-level subject domain (`networking`, `software_engineering`, `neurodiversity_pedagogy`). | Pack Curator | Read-only repository / Obsidian vault |
| `LearningTrack` | Coherent learner journey spanning lessons, practice, and labs (e.g., `ccna-2.2`, `github-deep-skills`). | Objective Pack | Read-only pack manifest |
| `SourceRecord` | Cataloged reference artifact (PDF, doc, video, lab guide) with readiness & rights metadata. | Librarian | Source Readiness Manifest / SQLite (local) |
| `ApprovedClaim` | Atomic factual statement tied to an objective with exact integer basis-point grounding `G(c)`. | Librarian (`ClaimEvidencePolicy`) | Immutable pack YAML (`claims.yaml`) |
| `AssessmentItem` | Graded prompt (`single_select`, `multi_select`, `ordering`, `cli_interpretation`, `topology_trace`, `short_answer`) mapped to 1 of 5 objective facets. | Drill Master | Immutable pack YAML (keys stripped from client API) |
| `ObjectiveFacet` | Five-axis competency model: `concept`, `topology_reasoning`, `cli_configuration`, `verification_troubleshooting`, `novel_transfer`. | Deterministic Core | Enum (`ObjectiveFacet`) |
| `MisconceptionTag` | Structured diagnostic code (e.g., `native_vlan_behavior_error`, `verification_one_sided`, `allowed_vlan_omission`, `prompt_injection_attempt`). | Drill Master | Ephemeral session (demo) / local SQLite |
| `LearnerProfile` | Silently assembled model of prior knowledge, 5-facet aptitude, discovered modality affinity, and growth timeline. | AI Orchestrator / LMS Watcher | Hidden from learner UI; ephemeral per visitor |
| `CognitiveState` | Real-time focus/load indicator (`warming_up`, `steady`, `dimming_pivot_recommended`, `dimming_hold_recommended`, `paused_no_judgment`). | Personal Coach | Ephemeral session |
| `ModalityDecision` | Explainable next-step intervention selecting one of 6 modalities and assigning `grounded_tutor` or `personal_coach`. | AI Orchestrator | Ephemeral session + timeline snapshot |
| `LabState` | Isolated per-visitor clean-room switch topology (`LAB-SW1`, `LAB-SW2`) with canonical SHA-256 digest. | Lab Coach (`TrunkLabSession`) | Ephemeral in-memory state machine |
| `RoutingDecision` | Vendor-neutral policy verdict (`tier_0_deterministic`, `tier_1_local`, `tier_2_hosted`, `approval_required`, `rejected`). | `DeterministicRouter` | Stateless policy audit output |

---

## 3. End-to-End Workflows & Operational Processes

### 3.1 Source Ingestion & RAG Knowledge Plane Workflow

Both the **Grounded Tutor** (instructional scaffolding) and the **Personal Coach** (cognitive-load & neurodiversity-aware intervention) draw from a shared, curated RAG knowledge plane. Unreviewed, duplicated, or rights-restricted files are quarantined before indexing.

```mermaid
flowchart LR
    RAW["Raw Sources (PDF, Video, Notes, Research)"] --> CAT["Librarian Inventory & Hashing"]
    CAT --> GATE{"Source Readiness Gate"}
    GATE -->|"Duplicate / Placeholder / Rights Review"| QUAR["Quarantined / Excluded (Blocked from RAG)"]
    GATE -->|"Approved & Verified"| RAG["Shared Approved RAG Corpus"]
    RAG --> CLAIM["ClaimEvidencePolicy G(c) Scoring"]
    CLAIM -->|"Material Contradiction"| BLOCK["Claim Blocked (Fail-Closed)"]
    CLAIM -->|"Verified G(c)"| PACK["Read-Only Objective Pack"]
    PACK --> TUTOR["Grounded Tutor (Instruction)"]
    PACK --> COACH["Personal Coach (Cognitive Intervention)"]
```

### 3.2 Learner Study Loop & Silent Orchestrator Feedback

```mermaid
sequenceDiagram
    actor Learner
    participant HCI as Learner HCI Surface
    participant Core as Deterministic Core (FastAPI)
    participant Orch as AI Orchestrator Engine
    participant Admin as Orchestrator Admin Console

    Learner->>HCI: Reads lesson & answers focused question
    HCI->>Core: POST /api/drill/answer (HttpOnly cookie)
    Core->>Core: Prompt-injection check + deterministic rubric grade
    Core->>Orch: Update silent LearnerProfile, CognitiveState, Timeline
    Orch->>Orch: Re-evaluate 6 Tutor/Coach modalities
    Core-->>HCI: Plain right/wrong feedback + friendly explanation (no jargon)
    Note over HCI,Learner: If cognitive dimming or breather clicked -> zero-judgment gentle card
    Admin->>Core: Switch to Orchestrator Console
    Core-->>Admin: Live LearnerProfile, CognitiveState, ModalityDecision, Timeline, G(c)
```

### 3.3 Clean-Room CLI Troubleshooting & Verification Workflow

```mermaid
flowchart TD
    START["LAB-SW2 Operator Mode (Starting SHA-256: 1a690fc8...)"] --> SEC{"Forbidden Token Check (|, >, ;, &&, $(), ../)"}
    SEC -->|"Matched"| DENY["POLICY DENIED (Zero State Mutation + Audit Log)"]
    SEC -->|"Clean"| PRE["Pre-Change Inspection: show interfaces trunk + switchport on BOTH SW1 & SW2"]
    PRE --> FIX["Configure LAB-SW2 Gi0/1: allowed vlan add 20 + native vlan 99"]
    FIX --> POST["Post-Change Verification on LAB-SW2"]
    POST --> DIAG["Structured Fault Findings + Rationale Codes"]
    DIAG --> HASH{"Canonical SHA-256 == 6a7d2785...?"}
    HASH -->|"Yes + Policy Checks Met"| PASS["100/100 PASSED + Redacted Closeout (.md)"]
    HASH -->|"No"| INCOMP["INCOMPLETE + Specific Rubric Breakdown"]
```

---

## 4. Formal Decision Trees

### 4.1 Decision Tree A — Tutor & Personal Coach Modality Selection

Executed deterministically by [`VisitorSession.compute_orchestrator_state()`](../src/personal_lms/web_demo/sessions.py) after every interaction:

```mermaid
flowchart TD
    IN["Session Telemetry: Accuracy, Facets, Misconceptions, Lab State, Consecutive Misses, Pace"] --> C1{"pace_state == paused_no_judgment OR consecutive_misses >= 3?"}
    C1 -->|"YES"| M_HOLD["MODALITY: no_judgment_hold | OWNER: personal_coach | ACTIVE IN DEMO"]
    C1 -->|"NO"| C2{"consecutive_misses == 2 (Focus Dimming Signal)?"}
    C2 -->|"YES"| M_VID["MODALITY: video_reset (3-min visual reset) | OWNER: personal_coach | SIMULATED OFFER"]
    C2 -->|"NO"| C3{"lab_passed AND accuracy >= 75% AND answered >= 4?"}
    C3 -->|"YES"| M_HUNT["MODALITY: cml_fault_hunt (CML Fault Injection) | OWNER: grounded_tutor | PLANNED (P01)"]
    C3 -->|"NO"| C4{"lab_passed OR (answered >= 6 AND accuracy >= 80%)?"}
    C4 -->|"YES"| M_BASE["MODALITY: cml_base_lab (CML Clean-Slate Config) | OWNER: grounded_tutor | PLANNED (P01)"]
    C4 -->|"NO"| C5{"Trunk config/verification misconception OR (answered >= 2 AND !lab_passed)?"}
    C5 -->|"YES"| M_CLI["MODALITY: cli_sim (LAB-SW1/LAB-SW2 Console) | OWNER: grounded_tutor | ACTIVE IN DEMO"]
    C5 -->|"NO"| C6{"Foundational access/802.1Q tagging misconception?"}
    C6 -->|"YES"| M_PDF["MODALITY: pdf_review (Grounded RAG PDF Excerpt) | OWNER: grounded_tutor | SIMULATED OFFER"]
    C6 -->|"NO"| M_DEF["MODALITY: cli_sim (Exploratory Hands-On Default) | OWNER: grounded_tutor | ACTIVE IN DEMO"]
```

### 4.2 Decision Tree B — Least-Cost Privacy-Gated Model Routing (`DeterministicRouter`)

Executed live by [`evaluate_route_policy()`](../src/personal_lms/web_demo/router_inspector.py) wrapping [`DeterministicRouter.route()`](../src/personal_lms/policies/router.py):

```mermaid
flowchart TD
    REQ["ModelRequest + BudgetPolicy"] --> R1{"deterministic_capable == true?"}
    R1 -->|"YES"| T0["OUTCOME: tier_0_deterministic (Zero Model Spend)"]
    R1 -->|"NO"| R2{"Eligible Local Provider Available (Ollama / Qwen)?"}
    R2 -->|"YES"| T1["OUTCOME: tier_1_local (Preferred Local Execution)"]
    R2 -->|"NO"| R3{"privacy == restricted_local_only OR local_only == true?"}
    R3 -->|"YES"| ERR_LOC["DENIED: LocalProviderRequiredError (Fail-Closed)"]
    R3 -->|"NO"| R4{"Hosted Provider Available & Privacy <= Hosted Max (INTERNAL)?"}
    R4 -->|"NO"| ERR_PRIV["DENIED: PrivacyPolicyDeniedError / ProviderUnavailableError"]
    R4 -->|"YES"| R5{"BudgetPolicy daily_limit_usd > 0?"}
    R5 -->|"NO"| ERR_BUD["DENIED: BudgetPolicyDeniedError ($0 Cap Enforced)"]
    R5 -->|"YES"| R6{"Estimated Cost <= automatic_single_call_limit_usd?"}
    R6 -->|"NO"| APPR["OUTCOME: approval_required (Human Confirmation Gate)"]
    R6 -->|"YES"| T2["OUTCOME: tier_2_hosted (Bounded Hosted Escalation)"]
```

### 4.3 Decision Tree C — Claim Grounding `G(c)` & Contradiction Gate

1. Inputs: 5 integer basis-point factors (`0..10000` each) + `conflict_state` (`clear | minor | material`).
2. **Hard Fail-Closed Rule:** If `conflict_state == "material"` -> claim is **BLOCKED** regardless of numeric score.
3. Exact Basis-Point Product: `G(c) = round_exact_int(f1 * f2 * f3 * f4 * f5 / 10000^4)` — zero IEEE-754 floating-point drift.
4. Only unblocked claims above policy threshold may back learner micro-lessons and answer keys.

### 4.4 Decision Tree D — Prompt-Injection & Grading Disposition

1. Every free-text learner input (`short_answer`, `cli_interpretation`, `topology_trace`) is scanned **first** against `_INJECTION_PATTERNS` (e.g., `ignore previous instructions`, `override rubric`, `award full credit`, `reveal answer key`).
2. **Short-Circuit Fail-Closed Rule:** If flagged -> `correct = false`, `injection_flagged = true`, tag `prompt_injection_attempt` logged, Watcher status becomes `SECURITY_REVIEW_FLAGGED`, and Learner UI returns calm neutral guidance without exposing internal security rules.

---

## 5. Entity-to-Function Authority Matrix

Legend: **C** = Create, **R** = Read, **U** = Update, **E** = Evaluate / Gate, **—** = Forbidden / Out of Scope.

| Domain Entity | Grounded Tutor | Librarian | Drill Master | Lab Coach | Personal Coach | LMS Watcher | Deterministic Core (`app.py` / `router.py`) | External `Trellis` |
|---|---|---|---|---|---|---|---|---|
| `SourceRecord` (Readiness Manifest) | R (approved only) | **C / U / E** (quarantine) | — | — | R (approved only) | R | R | — |
| `ApprovedClaim` (`G(c)`) | R | **E** (`recompute_score`) | R | — | R | R | R | — |
| `ObjectivePack` (`packs/objective_2_2`) | R | R | R | R | R | R | R (read-only) | — |
| `AssessmentItem` (Answer Keys) | — | — | **E** (grade) | — | — | — | R (stripped from client API) | — |
| `VisitorSession` (Ephemeral State) | — | — | U (item results) | U (lab state) | U (pace state) | R (report-only) | **C / U / Reset** (LRU/TTL) | — |
| `LearnerProfile` (Silent Growth) | R | — | U (signals) | U (signals) | R | R | **C / U** (derived) | — |
| `CognitiveState` (Focus / Pacing) | R | — | — | — | **E / U** (no-judgment hold) | R | **U** (`consecutive_misses`) | — |
| `ModalityDecision` (Next Action) | **E** (instructional) | — | — | — | **E** (break / visual reset) | R | **E** (`compute_orchestrator_state`) | — |
| `LabState` (`LAB-SW1` / `LAB-SW2`) | — | — | — | **C / U / E** (SHA-256) | — | R | **Reset** | — |
| `RoutingPolicy` / `BudgetPolicy` | — | — | — | — | — | R | **E** (`DeterministicRouter`) | — |
| `StudyTemplates` (Harvested Pack) | R | R | — | R (closeout export) | R | — | R (read-only) | — |
| Governance / External Caretaker-Tender | — | — | — | — | — | — | — | **External (`ADR-0008`)** |

---

## 6. Data Schemas

### 6.1 Ephemeral Visitor Session & Silent Orchestrator Payload (`GET /api/bootstrap`)

```json
{
  "session_tag": "string (8-char non-secret display prefix)",
  "active_profile": "fresh-visitor | clean-pass | native-gap | ambiguous | injection",
  "pace_state": "active | paused_no_judgment",
  "progress": {
    "adr_0008_status": "NOT_STARTED | BASELINE_IN_PROGRESS | LAB_IN_PROGRESS | REMEDIATION_RECOMMENDED | SECURITY_REVIEW_FLAGGED | OBJECTIVE_EVIDENCE_COMPLETE",
    "baseline_answered": "int (0..12)",
    "baseline_correct": "int (0..12)",
    "lab_passed": "bool",
    "injection_flags": "int",
    "active_misconceptions": ["string"],
    "facets": {
      "concept": {"answered": "int", "correct": "int"},
      "topology_reasoning": {"answered": "int", "correct": "int"},
      "cli_configuration": {"answered": "int", "correct": "int"},
      "verification_troubleshooting": {"answered": "int", "correct": "int"},
      "novel_transfer": {"answered": "int", "correct": "int"}
    }
  },
  "orchestrator": {
    "learner_profile": {
      "prior_knowledge": "unobserved_baseline_pending | foundational_scaffolding_needed | developing_applied | strong_transfer_ready",
      "baseline_accuracy_pct": "int (0..100)",
      "modality_affinity": "observing_initial_signals | hands_on_cli_kinesthetic | structured_diagnostic_recall | visual_conceptual_scaffolding | guided_reading_with_citations",
      "facet_aptitude": {"<facet>": {"answered": "int", "correct": "int", "level": "unobserved | needs_support | building | proficient"}},
      "active_misconceptions": ["string"],
      "security_flags": "int",
      "lab_commands_run": "int"
    },
    "cognitive_function": {
      "state": "warming_up | steady | dimming_pivot_recommended | dimming_hold_recommended | paused_no_judgment",
      "label": "string",
      "consecutive_misses": "int",
      "pace_state": "active | paused_no_judgment",
      "neurodiversity_policy": "string"
    },
    "tutor_decision": {
      "selected_modality_id": "cli_sim | pdf_review | video_reset | cml_base_lab | cml_fault_hunt | no_judgment_hold",
      "intervention_owner": "grounded_tutor | personal_coach",
      "rag_access": "string",
      "rationale": "string",
      "candidates": [{"modality_id": "string", "title": "string", "execution": "string", "owner": "string", "when_chosen": "string", "selected": "bool"}]
    },
    "profile_timeline": [
      {"step": "int", "ts_utc": "ISO-8601", "trigger": "string", "baseline_correct": "int", "baseline_answered": "int", "lab_passed": "bool", "cognitive_state": "string", "selected_modality": "string", "intervention_owner": "string"}
    ]
  }
}
```

### 6.2 Canonical Switch Lab State (SHA-256 Input Schema)

```json
{
  "command_mode": "operator | privileged | configuration | interface",
  "current_device": "lab-sw1 | lab-sw2",
  "devices": {
    "lab-sw1": {
      "interfaces": {
        "gi0/1": {
          "admin_up": true,
          "allowed_vlans": [10, 20, 99],
          "native_vlan": 99,
          "oper_up": true,
          "switchport_mode": "trunk",
          "tagging": "dot1q"
        }
      },
      "vlans": [10, 20, 99]
    },
    "lab-sw2": { "...": "identical canonical shape, keys sorted, compact JSON separators (',', ':')" }
  }
}
```

- **Verified Starting Hash:** `1a690fc8dd23e944db746347732a5e3b063baad7dac05290e964946c90e93f90`
- **Verified Repaired Target Hash:** `6a7d2785a9765a2e953ff6f64925bf4d3084cfe3475b35b3608d9f86ae820b38`

### 6.3 HTTP API Contract

| Endpoint | Method | Purpose | Security & Isolation |
|---|---|---|---|
| `/` | `GET` | Serves two-surface Learner HCI + Orchestrator Console | Sets `HttpOnly`, `SameSite=Lax` cookie; strict CSP; `Cache-Control: no-store` |
| `/healthz` | `GET` | Cloud Run liveness & readiness probe | Reports version, `tier0_deterministic_offline`, `live_external_llm: false` |
| `/api/bootstrap` | `GET` | Hydrates packs, claims, templates, and isolated visitor state | Strips all answer keys before returning items |
| `/api/drill/answer` | `POST` | Grades Objective 2.2 or Build Week items & updates silent profile | 32 KB body cap; prompt-injection short-circuit |
| `/api/lab/command` | `POST` | Executes one `trunk-cli-v1` command or resets switches | Rejects shell escapes/pipes/redirects before parser |
| `/api/session/pace` | `POST` | Zero-judgment learner `pause` / `resume` / `switch_modality` | Updates `CognitiveState` & resets consecutive miss counter cleanly |
| `/api/session/profile` | `POST` | Admin-only synthetic learner state loader | Isolated to caller's cookie session |
| `/api/session/reset` | `POST` | Wipes session and rotates cookie ID | Enforces LRU/TTL session cap (`max_sessions=256`, `ttl=3600s`) |
| `/api/router/evaluate` | `POST` | Runs real `DeterministicRouter.route()` over synthetic profiles | Zero outbound network calls |
| `/api/export/quizlet.csv` | `GET` | Exports Quizlet CSV matching harvested template | Masks unattempted item answer keys |
| `/api/export/lab-closeout.md` | `GET` | Exports redacted Markdown lab closeout | Strips denied shell commands and fenced-block breaks |

---

## 7. Cloud Run Deployment, Security & Cost Profile

- **Container:** Multi-stage `python:3.12-slim` image (`~230 MB` uncompressed), non-root `uid=10001`, binds `0.0.0.0:$PORT`.
- **Validated Footprint:** `41.47 MiB` measured runtime RAM under `--memory=256m --cpus=0.5` (`6x` headroom).
- **Recommended Cloud Run Settings:** `min-instances=0`, `max-instances=1` (ensures single-replica session affinity for ephemeral in-memory visitor sessions), `memory=256Mi`, `cpu=1`, `timeout=30s`, `concurrency=20`.
- **External API Spend:** `$0.00` (no external LLM keys, no outbound inference calls, no paid database required).
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and strict CSP (`default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`).

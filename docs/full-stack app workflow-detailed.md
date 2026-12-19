<div style="margin: 0 -40px;">

# Full-Stack Application Workflow


A structured, gate-driven engineering workflow for building a full-stack application—treating every artifact as a **context contract** so AI-assisted coding stays deterministic from idea validation to hyperscaler telemetry.

---

## Workflow Diagram

<p align="center">
  <img src="full-stack%20app%20workflow.jpeg" alt="Full-stack application workflow: ten steps from idea to continuous performance monitoring, grouped into four phases, with a feature build loop at step 8 and a feedback loop from step 10 back to step 2" width="100%" />
</p>

The diagram groups the work into four phases. The numbers on its boxes are the phase numbers used in the rest of this document:

| Diagram group | Boxes in the diagram | Phases below |
| :--- | :--- | :--- |
| **Phase 1: Discovery** | 1. Idea, 2. Validation & Competitive Analysis | 1–2 |
| **Phase 2: Specification** | 3. PRD & Feature Validation, 4. Architecture & Tech Stack Spec, 5. Implementation Plan, 6. Mockup | 3, 4, 5–6 |
| **Phase 3: Setup & Build** | 7. Workspace & Agent Setup, 8. Feature Build Loop | 7, 8 |
| **Phase 4: Deployment & Observability** | 9. Hyperscaler Deployment, 10. Continuous Performance Monitoring | 9, 10 |

---

## Executive Lifecycle Matrix

| Phase | Stage Name | Primary Inputs | Key Actions & Gates | Exit Artifact(s) | Loop / Exit Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1–2** | Discovery, Validation & Differentiation | Raw problem statement, concept | Validate demand; scan competitors; map pain points to features | `discovery/validation-and-competitors.md` | Branch to Phase 3 (with or without competitors) |
| **3** | PRD & Feature Gate Validation | Feature candidate table | Draft PRD, NFRs, edge cases; validate every feature for ROI & scope | `docs/prd.md` | Every item marked `Approved` or `Deferred` |
| **4** | Architecture & Component Design | Approved PRD | Define boundaries, stack, DB/API contracts, secrets & security | `docs/architecture.md`, ERD/API notes | Trade-offs explicitly documented |
| **5–6** | Implementation Plan & Mockups | Architecture spec, PRD | Sequence vertical slices; build Claude Design mockups & states | `docs/implementation-plan.md`, `design/mockups/*` | Dependencies & statuses initialized |
| **7** | Workspace & Agent Setup | All artifacts + mockups | Load context; configure standards, rules, and lifecycle hooks | Repo rules/config + dry-run hook logs | Dry-run verification passes |
| **8** | Feature Implementation Loop | Plan slice + harness | Implement → Test → Gate check; log blockers to scratchpad | Updated plan + `scratchpad.md` (no P0/P1) | Repeat until 100% `Completed` |
| **9** | Hyperscaler Deployment | Tested codebase, IaC | Provision staging/prod, secrets, migrations, rollbacks, smoke tests | Live deployment + runbook | Alerts & telemetry verified |
| **10** | Post-Launch Monitoring | Production SLIs, logs | Track latency, errors, unit cost, funnels; mine opportunities | Backlog / vNext proposals | Feeds back into Phase 2/3 |

---

## Phase-by-Phase Breakdown

### Phase 1–2: Discovery, Validation & Differentiation
* **Inputs:** Raw problem statement or product concept.
* **Actions:**
  1. Validate demand (target user, urgency, willingness to pay).
  2. Run a competitor scan. If competitors exist, document pricing, UX gaps, and recurring user complaints.
  3. Translate high-leverage pain points into candidate product features (tag each with *source: competitor gap vs. net-new*).
* **Exit Artifact:** `discovery/validation-and-competitors.md` (with a prioritized feature candidate table).

### Phase 3: PRD & Feature Gate Validation
* **Actions:**
  1. Draft the PRD (user stories, acceptance criteria, non-goals, edge cases, NFRs like auth/latency).
  2. **Validate every single feature** against feasibility, ROI, and scope before architecture begins—cut or defer anything without clear acceptance criteria.
* **Exit Artifact:** `docs/prd.md` (every feature marked `Approved` or `Deferred`).

### Phase 4: Architecture & Component Design
* **Actions:**
  1. Define system boundaries (frontend, API/backend, auth, database, queues, third-party integrations).
  2. Lock the tech stack and justify trade-offs (consistency, cost, operational complexity).
  3. Document data models, API contracts, and security/secrets boundaries.
* **Exit Artifact:** `docs/architecture.md` + ERD/API notes.

### Phase 5–6: Implementation Plan & Design Mockups
* **Actions:**
  1. Break the PRD + architecture into sequenced, testable feature slices (with dependencies and status fields: `Pending`, `In Progress`, `Blocked`, `Completed`).
  2. Create UI/UX mockups in **Claude Design** covering key states (empty, loading, error, happy path).
* **Exit Artifacts:** `docs/implementation-plan.md`, `design/mockups/*`.

### Phase 7: Workspace & Agent Setup (Claude Code)
* **Actions:**
  1. Load all artifacts (`prd.md`, `architecture.md`, `implementation-plan.md`, mockups) into your workspace context.
  2. Configure **coding standards** (linting, typing, naming, folder structure, API conventions).
  3. Configure **execution rules** (e.g., no silent schema changes, scoped diffs, explicit error handling).
  4. Configure **lifecycle hooks** (pre/post-edit formatting, typecheck/test triggers, stop/completion guards).
* **Exit Artifact:** Repo rules/config + hook definitions verified on a dry run.

### Phase 8: Feature Implementation Loop (Strict Definition of Done)
* **Actions (repeat per feature):**
  1. Set feature status to `In Progress` in `implementation-plan.md`.
  2. Implement vertical slice (UI + API + persistence/tests).
  3. **Test gate:** Unit, integration, and relevant UI/E2E checks must pass.
  4. **Branching rule:**
     * *Incomplete / blocked:* Do **not** mark complete. Append root cause, reproduction steps, and next action to `scratchpad.md` (and link the feature ID).
     * *Verified complete:* Update `implementation-plan.md` to `Completed` and clear/resolve the scratchpad entry.
* **Exit Artifact:** All plan items `Completed`; `scratchpad.md` has zero open P0/P1 blockers.

### Phase 9: Hyperscaler Deployment
* **Actions:**
  1. Provision environments (staging → production) via IaC, configure managed secrets, DB migrations, and rollback strategy.
  2. Run smoke tests and verify observability pipelines (logs, metrics, traces, error alerts).
* **Exit Artifact:** Live deployment + runbook/rollback record.

### Phase 10: Post-Launch Monitoring & Opportunity Mining
* **Actions:**
  1. Track SLIs (latency, error rate, saturation), cost per tenant/request, and funnel drop-offs.
  2. Convert anomalies and user behavior signals into backlog items—feeding back into Phase 2/3 for vNext iterations.

---

## Practical Guardrails & Artifact Governance

| Guardrail | Rule | Failure Mode Prevented |
| :--- | :--- | :--- |
| **Single source of truth for status** | Only `implementation-plan.md` tracks completion; `scratchpad.md` records *why* a feature is incomplete. | Conflicting status reports across docs and chat logs |
| **No "Done" without proof** | Tie `Completed` checkboxes to a test command or verification note. | Prematurely marking partial/broken slices as complete |
| **Artifact budget** | Keep `prd.md` and `architecture.md` modular and link detailed schemas/specs. | Context rot and drift during long feature loops |

</div>

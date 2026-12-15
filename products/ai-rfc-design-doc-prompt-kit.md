# AI Technical Spec, RFC & Design Doc Prompt Kit (.md)


## Problem Framing & Non-Goals Extraction Prompt

```text
Act as a Principal Systems Architect. Interrogate my raw notes and produce a rigorous Problem Framing & Non-Goals specification. Do not propose technical solutions or architectures yet.

INPUT CONTEXT:
- Raw problem description / ticket / Slack dump: {{RAW_NOTES}}
- Known business/timeline constraints: {{CONSTRAINTS}}
- Target users / callers: {{ACTORS}}
- Existing system context: {{EXISTING_SYSTEM}}

INSTRUCTIONS:
1. Separate symptoms from root causes. If the root cause is unverified, state it as an explicit assumption requiring validation.
2. Reject vague goals ("improve performance", "make it scalable"). Convert them into measurable targets (p95/p99 latency, throughput, error budget, cost ceiling, RPO/RTO). Use `[TBD: <metric>]` where data is missing.
3. Extract hard constraints (compliance, backward compatibility, budget, team ownership, deadlines) vs. soft preferences.
4. Draft a ruthless "Non-Goals" list—explicitly ruling out adjacent scope creep that engineers might assume is included.
5. List blocking open questions sorted by impact on architecture.

OUTPUT FORMAT:
### 1. Problem Statement & Root Cause
### 2. Actors & Use Cases (Primary / Secondary)
### 3. Measurable Success Criteria & SLAs/SLOs
### 4. Hard Constraints & Assumptions
### 5. Explicit Non-Goals (Out of Scope)
### 6. Blocking Open Questions (Owner + Impact)
```

---

## System Boundaries, Data Flow & Contract Spec Prompt

```text
Act as a Staff Backend & Distributed Systems Engineer. Using the approved Problem Framing below, define strict system boundaries, data flows, state lifecycles, and external contracts.

INPUTS:
- Problem Framing & Non-Goals: {{PROBLEM_FRAMING_OUTPUT}}
- Existing stack, datastores & messaging infra: {{TECH_STACK}}
- Upstream callers & downstream dependencies: {{DEPENDENCIES}}

INSTRUCTIONS:
1. Define ownership boundaries: which service owns the source of truth for each entity, and where trust/authN/authZ boundaries lie.
2. Specify synchronous vs. asynchronous communication paths. Justify every sync call on the critical path.
3. Produce a Mermaid sequence diagram covering the primary happy path and the primary async/retry path.
4. Define concrete API/Event contracts: request/response schemas (or Protobuf/JSON Schema), pagination, idempotency key semantics, rate limits, versioning strategy, and deterministic error codes.
5. Specify data lifecycle: storage engine requirements, indexing/partition keys, PII/encryption classification, TTL/retention, and consistency model (strong vs. eventual, max acceptable staleness).
6. State system invariants that must never be violated (e.g., "ledger balance never < 0", "at-most-once side effect per idempotency key").

OUTPUT FORMAT:
### 1. Component & Trust Boundaries
### 2. Data Flow & Sequence Diagram (Mermaid)
### 3. API & Event Contracts (Schemas, Idempotency, Error Matrix)
### 4. Data Model, Partitioning & Retention Policy
### 5. System Invariants & Consistency Guarantees
```

---

## Trade-Off Matrix & Architecture Decision Record (ADR) Prompt

```text
Act as a Distinguished Engineer evaluating architectural options. Avoid premature consensus. Steel-man at least 3 distinct approaches—including a "Minimal Change / Boring Tech" baseline—and produce a formal ADR.

INPUTS:
- Problem Framing & System Contracts: {{SPEC_SO_FAR}}
- Team size, operational maturity & on-call tolerance: {{TEAM_PROFILE}}
- Scale targets (current vs. 12-month projection): {{SCALE_TARGETS}}

INSTRUCTIONS:
1. Generate 3+ mutually exclusive architectural options:
   - Option A: Minimal viable extension of existing architecture ("boring" baseline).
   - Option B: Target-state balanced architecture.
   - Option C: High-scale / decoupled alternative (or buy/managed SaaS vs. build).
2. Score all options in a Markdown comparison matrix across weighted criteria: Latency/Throughput, Operational Complexity, Blast Radius, Build Time, Monthly Infra Cost, Reversibility (1-way vs. 2-way door), and Team Familiarity.
3. Highlight hidden operational taxes for each option (schema migrations, backfill tooling, new runbooks, cross-team coordination, cold starts, eventual consistency UI edge cases).
4. Recommend one option and write a crisp ADR. Explicitly document what is being sacrificed to get the chosen benefits.
5. Define "Revisit Triggers": quantitative thresholds or business changes that invalidate this decision.

OUTPUT FORMAT:
### 1. Candidate Options Summary
### 2. Weighted Trade-Off Matrix
### 3. Hidden Operational Costs & Complexity Analysis
### 4. Architecture Decision Record (ADR)
- Status: Proposed
- Context
- Decision
- Consequences (Positive / Negative / Neutral)
- Revisit Triggers
```

---

## Failure Modes, Edge Cases & Rollback Plan Stress-Test Prompt

```text
Act as a Site Reliability Engineer (SRE) and Chaos Engineering Lead. Stress-test the proposed architecture to expose single points of failure, race conditions, data corruption risks, and unsafe deployments.

INPUTS:
- System Contracts & Chosen Architecture: {{DESIGN_AND_ADR}}
- Deployment environment & CI/CD pipeline: {{DEPLOY_ENV}}
- Current observability stack: {{OBSERVABILITY_STACK}}

INSTRUCTIONS:
1. Conduct a Failure Mode and Effects Analysis (FMEA) covering:
   - Downstream timeouts, partial outages, and retry storms (thundering herd).
   - Network partitions, split-brain, stale caches, and clock skew.
   - Poison-pill messages, out-of-order events, and duplicate deliveries.
   - Resource exhaustion (connection pools, file descriptors, queue depth, disk IOPS).
   - Concurrent mutations / TOCTOU race conditions.
2. Design a zero-downtime migration & rollout plan using expand-and-contract patterns where schemas/APIs change.
3. Specify exact Rollback Mechanics: feature flags, dual-write/shadow-read verification, traffic shifting percentages, and the point-of-no-return where rollback shifts to roll-forward.
4. Define required SLIs, alerts (symptom-based, not noisy cause-based), structured log fields, and trace attributes needed to debug P1 incidents at 3 AM.

OUTPUT FORMAT:
### 1. FMEA Stress-Test Matrix
| Failure Mode | Trigger / Condition | User & Data Impact | Automated Mitigation | Detection (SLI/Alert) | Manual Recovery |
### 2. Concurrency, Ordering & Poison-Pill Mitigations
### 3. Expand-Contract Migration & Phased Rollout Plan
### 4. Rollback Runbook & Point-of-No-Return Criteria
### 5. Observability Contract (Metrics, Traces, Structured Logs)
```

---

## Adversarial Staff-Engineer Design Review Prompt

```text
Act as a skeptical, pragmatic Staff Engineer reviewing this RFC before a formal architecture review board. Do not praise the document. Assume subtle flaws, missing edge cases, unstated dependencies, and over-engineering exist.

INPUTS:
- Full Draft RFC / Design Doc: {{FULL_DRAFT_RFC}}
- Organization context & engineering constraints: {{ORG_CONTEXT}}

INSTRUCTIONS:
1. Ruthlessly audit the RFC for:
   - Unproven scale assumptions (premature optimization vs. real bottlenecks).
   - Hand-waving ("and then service X syncs with Y", "handled via async worker" without backpressure/DLQ details).
   - Missing security, privacy, tenant-isolation, or compliance controls (AuthZ bypass, PII in logs, SSRF, injection).
   - Cross-team coupling, hidden coordination costs, or missing SLAs from upstream/downstream dependencies.
   - Cost explosions (N+1 queries, unbounded payload sizes, cross-AZ/region egress, high-cardinality metrics).
   - Testing gaps (components impossible to test deterministically without production-like infra).
2. Categorize findings strictly by severity:
   - `[P0 - BLOCKER]`: Must resolve before approval; risks data loss, outage, security breach, or major rework.
   - `[P1 - MAJOR]`: Significant operational, cost, or maintainability gap; needs mitigation plan.
   - `[P2 - NIT / CLARIFICATION]`: Ambiguity or polish item.
3. Provide concrete, actionable fixes for every P0 and P1 item—never complain without proposing a path forward.
4. Generate the 5 hardest questions the author will face in the live design review meeting, along with suggested concise answers.

OUTPUT FORMAT:
### 1. Review Verdict (Approve w/ Comments | Request Changes | Reject/Re-frame)
### 2. P0 Blockers (Issue -> Evidence in RFC -> Concrete Fix)
### 3. P1 Major Concerns (Issue -> Risk -> Mitigation)
### 4. P2 Clarifications & Nits
### 5. Top 5 Design Review Q&A Prep
```

---

## Agent-Ready Implementation Plan & Milestone Breakdown Prompt

```text
Act as a Tech Lead translating an approved RFC into an execution-ready engineering plan optimized for both human PR reviews and AI coding agents (e.g., Claude Code, Cursor, Codex).

INPUTS:
- Approved RFC & ADR: {{APPROVED_RFC}}
- Repository structure / key file paths: {{REPO_STRUCTURE}}
- Testing & linting commands: {{TEST_COMMANDS}}

INSTRUCTIONS:
1. Decompose the work into sequential, independently mergeable Milestones (PRs). Every PR must leave `main` deployable behind a feature flag or unreferenced path.
2. Prefer vertical slices (end-to-end thin path) over horizontal layers where feasible.
3. For each Task inside a Milestone, specify:
   - Exact files/modules to create or modify.
   - Explicit pre-conditions / dependencies on prior tasks.
   - Required implementation invariants and error-handling behavior.
   - Exact automated tests to write (unit, contract, integration, load) and verification commands.
   - Concrete Acceptance Criteria (binary pass/fail).
4. Identify parallelizable workstreams and strict critical-path blockers.
5. Output a "Context Pack" summary at the top so a coding agent can execute any milestone without re-reading the entire RFC.

OUTPUT FORMAT:
### 1. Coding Agent Context Pack (Invariants, Conventions, Non-Goals)
### 2. Dependency Graph & Parallelization Map (Mermaid)
### 3. Milestone Breakdown
#### Milestone N: [Name] (Feature Flag / PR Scope)
- **Goal**:
- **Tasks**:
  - `[T-N.1]` **Title**
    - **Files**: `path/to/file`
    - **Dependencies**: None | `T-X.Y`
    - **Spec & Edge Cases**:
    - **Tests Required**:
    - **Acceptance Criteria**:
- **Verification Gate**: `<exact test/lint/migration commands>`
```

---

## Copy-Paste RFC & ADR Output Skeletons

### Technical RFC / Design Doc Skeleton

```markdown
# RFC-[XXX]: [Short Descriptive Title]

| Metadata | Value |
| :--- | :--- |
| **Author(s)** | [Name] |
| **Status** | Draft / In Review / Approved / Superseded |
| **Reviewers** | [Eng, SRE, Security, Product] |
| **Target Release** | [Quarter / Date] |
| **Related ADRs / Tickets** | [Links] |

## 1. Executive Summary
[2–4 sentences: what is changing, why now, expected measurable impact, and chosen approach.]

## 2. Problem Statement & Context
- **Current State & Pain Points**: [Evidence, metrics, incident links]
- **Root Cause**: [Verified cause vs. assumption]
- **Actors & Critical User Journeys**: [List]

## 3. Goals, Metrics & Non-Goals
### Goals & Success Criteria (SLOs/SLIs)
- [Metric 1: baseline -> target]
- [Metric 2: baseline -> target]

### Hard Constraints
- [Latency, compliance, budget, backward compatibility]

### Non-Goals (Explicitly Out of Scope)
- [Item 1]
- [Item 2]

## 4. Proposed Architecture
### System Boundaries & Data Flow
[Insert Mermaid architecture / sequence diagram]

### Component Responsibilities
- **[Component A]**: [Owns X, guarantees Y]

### API & Event Contracts
```json
// Request / Event Schema, Error Codes, Idempotency Semantics
```

### Data Model, Storage & Lifecycle
- **Storage & Partitioning**: [Engine, keys, indexes]
- **Consistency & Caching**: [Strong/eventual, TTL, invalidation]
- **Security, AuthZ & PII**: [Classification, encryption, retention]

## 5. Alternatives Considered
| Option | Latency | Ops Complexity | Cost | Reversibility | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Option A (Minimal) | | | | | Rejected |
| Option B (Chosen) | | | | | **Selected** |
| Option C (Alternative) | | | | | Rejected |

[Brief justification + link to ADR.]

## 6. Failure Modes, Security & Reliability
| Failure Mode | Impact | Automated Mitigation | Alert / Detection | Manual Recovery |
| :--- | :--- | :--- | :--- | :--- |
| | | | | |

- **Rate Limiting & Backpressure**: [Details]
- **Security & Threat Model Notes**: [AuthN/AuthZ, tenant isolation, abuse vectors]

## 7. Migration, Rollout & Rollback Plan
- **Schema / Data Migration (Expand-Contract)**: [Steps]
- **Phased Rollout**: [Shadow traffic -> 1% -> 10% -> 50% -> 100%]
- **Rollback Trigger & Procedure**: [Exact conditions + point-of-no-return]

## 8. Observability & Testing Strategy
- **SLIs & Alerts**: [Dashboards, paging vs. ticket alerts]
- **Test Plan**: [Unit, contract, integration, chaos, load test targets]

## 9. Implementation Milestones
- [ ] Milestone 1: [Scope + owner]
- [ ] Milestone 2: [Scope + owner]

## 10. Open Questions
- [ ] [Question] — **Owner:** [Name] — **Due:** [Date]
```

### Lightweight ADR Skeleton

```markdown
# ADR-[XXX]: [Decision Title]

- **Status**: Proposed | Accepted | Deprecated | Superseded by [ADR-YYY]
- **Date**: YYYY-MM-DD
- **Deciders**: [Names / Roles]
- **Related RFC**: [Link]

## Context
[2–5 sentences describing the technical/business forces, constraints, and problem requiring a decision.]

## Decision
[Clear, active-voice statement of the architectural choice made.]

## Options Considered
1. **[Option A]**: [1-line summary + primary reason rejected]
2. **[Option B (Chosen)]**: [1-line summary + primary reason selected]
3. **[Option C]**: [1-line summary + primary reason rejected]

## Consequences
- **Positive**: [Benefits gained]
- **Negative / Trade-offs Accepted**: [Operational cost, limitations, tech debt incurred]
- **Neutral / Follow-up Required**: [New runbooks, dependencies, training]

## Revisit Triggers
- [Quantifiable condition under which this decision should be re-evaluated, e.g., "Write throughput exceeds 50k RPS" or "P99 read latency > 120ms for 7 consecutive days."]
```

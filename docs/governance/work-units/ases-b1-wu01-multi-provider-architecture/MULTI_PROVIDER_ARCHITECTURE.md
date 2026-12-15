# MULTI-PROVIDER ARCHITECTURE — ASES-B1-WU01

Mode: ARCHITECTURE DESIGN MISSION — READ-ONLY. No implementation performed, no
schema/contract/code/config changed.
Repository: `/mnt/d/AI/ASES-DeepSeek` (branch `uam-mvp`, HEAD `fc4f669` at time of
writing — verified unchanged from session start, see `MILESTONE_COMPLETION_REPORT.md`
§7).
Primary model this session: `claude-sonnet-5` / `anthropic` — VERIFIED from
`~/.hermes/logs/agent.log` (`API call #15/#16: model=claude-sonnet-5
provider=anthropic`), matching the directive's Primary Execution Model assignment.

Evidence legend (reused throughout this document set):
- **FACT** — read directly from source/tests in this session (file:line cited).
- **RE-CONFIRMED** — independently re-derived this session from source, and matches
  a prior investigation's finding (see §0).
- **DOC-CLAIM** — taken from an existing report, not independently re-executed this
  session.
- **ASSUMPTION / EXTERNAL** — public provider documentation, not present in this
  repository; never to be treated as implemented or verified.
- **PROPOSED** — a design recommendation in this document set; not implemented.
- **GAP** — a confirmed absence.

---

## 0. Provenance and Continuation Notice (required disclosure)

A prior, same-named investigation already exists on this machine:
`/home/tieucaca/ases-governance-reports/ASES-B1-WU01-MULTI-PROVIDER-ARCHITECTURE-DESIGN.md`
(925 lines, 71,164 bytes, written 2026-12-14T14:25 local, **outside** this
repository, read-only). It already covers the current architecture, the capability
matrix, the proposed `ProviderAdapter` interface, the correlation envelope, the
concurrency options, the budget/currency gaps, the UO/Harness²/DSH boundary
analysis, a backward-compatibility impact matrix, and Founder Decisions **FD-1
through FD-9** — the same FD-3..FD-9 numbering this mission's directive uses.

This document set **formalizes and re-structures** that prior investigation into the
exact governed, in-repository deliverable shape this mission's directive requires
(7 named files under `docs/governance/`, an explicit Option A/B comparison, 8 named
diagrams, a numbered Risk Register, a Work-Unit roadmap, and an explicit G1–G11
quality-gate self-check) — it does **not** re-derive the technical findings from
zero. Every load-bearing technical claim below was **independently re-verified**
this session by re-reading the live source files (`validation.py`, `claude_adapter.py`,
`policy.py`, `evaluator.py`, `decision.py`, `aggregator.py`, `snapshot.py`,
`evidence.py`, `cli.py`, `agg_cli.py`, their READMEs, and the full test suite), not
copied from the prior report on trust. Facts below are marked **RE-CONFIRMED** where
they match the prior report's finding exactly; any divergence would be called out
explicitly, and none was found.

Two discrepancies in the surrounding governance record are disclosed here because
they affect how this document set should be read:

1. A separate, later governance record
   (`docs/governance/work-units/token-efficiency-m1-m5-acceptance/APPROVED_DECISIONS.md`,
   "Open proposals" section) states that FD-2 through FD-9 "remain open ... except
   where explicitly reconciled in the separate B1 Readiness Report delivered
   alongside this Work Unit's completion report." **No file named `*READINESS*` (or
   any other title matching "B1 Readiness Report") exists anywhere under
   `/home/tieucaca/ases-governance-reports/` or in this repository** — a targeted,
   case-insensitive filename search found none. This is reported as a missing/never-
   created companion document, not resolved or fabricated here.
2. FD-1 ("B0/Token-Efficiency acceptance discrepancy") is recorded as **resolved**
   by that same later work unit's DEC-001/DEC-002 (Token Efficiency M1-M5 formally
   Founder-Accepted 2026-12-14, distinct from ASES Core B0). FD-2 ("gate `BLOCKED`
   on missing `--changed-files` is expected, not a defect") is a verifiable
   implementation fact, re-confirmed in this session (§3), not a business decision —
   it is treated here as **CONFIRMED** (technical verification), not as a Founder
   decision requiring sign-off. Neither FD-1 nor FD-2 is reopened by this document
   set. This mission's Founder Decision Register (`FOUNDER_DECISION_REGISTER.md`)
   covers **FD-3 through FD-9** per the directive's explicit scope, with FD-1/FD-2
   cited for continuity only.

---

## 1. Executive Summary

ASES REV3's Token Efficiency subsystem (commits `db8a593`…`68dcb41`, M1–M5,
Founder-Accepted 2026-12-14 per `token-efficiency-m1-m5-acceptance/APPROVED_DECISIONS.md:DEC-001`)
plus the Agent Provider Contract (`37dcae8`, `dce385b`) form a real, fully tested,
**single-provider** usage-governance pipeline: normalize → validate →
aggregate/dedup/quarantine → evaluate against budget policy → persist evidence →
admit/block (362 tests: 361 passed, 1 skipped, 0 failed — re-confirmed this session,
§3.4).

The schema and pipeline are already **provider-neutral in data shape**
(`provider_id` is a free string; nothing in `validation.py`/`aggregator.py`/
`evaluator.py` special-cases `claude-cli`), but there is exactly **one concrete
adapter** (`ClaudeCliAdapter`), **no formal adapter interface or registry**, **no
correlation identifiers** beyond `request_id`/`work_unit_id`/`provider_id`, **no
file-locking/atomic-write concurrency control** on evidence persistence, **no
currency field** (cost is USD-only by field name, not by enforced convention), and
**no project-level budget scope**. None of these are implementation defects in the
accepted M1-M5 scope — they are exactly the boundary that scope stopped at.

This design recommends an **additive-only** path to multi-provider support
(Option A, §6): a structural `ProviderAdapter` interface, an optional correlation
envelope, file-lock + atomic-rename evidence hardening, and one real second adapter
— all Class 0/1/2 changes that keep every existing required field, enum, and
dedup/budget semantic byte-identical, provable by the existing 362-test suite run
unmodified. No Class 3/4 (breaking/semantic) change is proposed for implementation.
**WU-A update (2026-12-15): Founder decisions FD-3 through FD-9 are now
APPROVED** (see `FOUNDER_DECISION_REGISTER.md`, as recorded via Work Unit WU-A).
Approval of a decision is not the same as implementation: every APPROVED FD below
still carries a separate `Implementation status: NOT IMPLEMENTED` and its own
named prerequisites; no WU-B through WU-H implementation Work Unit is authorized
by WU-A (FD-9 — WU-A ONLY).

---

## 2. Verified Current Architecture

```mermaid
flowchart LR
    subgraph Adapter["Provider adapter layer — Claude CLI ONLY"]
        CA["claude_adapter.py\nClaudeCliAdapter\nbuild_command / execute / normalize_usage"]
    end
    subgraph Contract["Agent Provider Contract"]
        SCH[("ases-provider/1\nases-exec-request/1\nases-exec-result/1\nases-usage/1")]
        VAL["validation.py\nvalidate_* functions"]
    end
    subgraph TE["Token Efficiency (M1-M5)"]
        EVB["evidence.py\nSHA-256 sidecar store"]
        AGG["aggregator.py\ndedup by request_id\nconflict quarantine"]
        POL["policy.py\nases-budget-policy/1"]
        EVL["evaluator.py\nALLOW/WARN/BLOCK/UNAVAILABLE"]
        DEC["decision.py\nases-budget-decision/1"]
    end
    CA -- "ases-usage/1 JSON" --> VAL --> EVB
    EVB -- "(record, ref) pairs" --> AGG
    POL --> EVL
    AGG -- "ases-usage-aggregate/1\nm3_input" --> EVL
    EVL --> DEC
    DEC -- "persisted via evidence.py" --> EVB
```

Verified facts (RE-CONFIRMED this session against `file:line`):

| # | Finding | Evidence |
|---|---|---|
| 1 | `provider_id` is a free string at schema level; no code path special-cases `claude-cli` | `usage.json:13`, `validation.py` (no literal `"claude-cli"` anywhere) |
| 2 | Exactly one concrete adapter exists | `enforcement/adapters/claude-cli/claude_adapter.py` — the only file defining `normalize_usage`/`execute` against a real provider |
| 3 | No `ProviderAdapter` interface/ABC/registry exists anywhere in the repository | confirmed by direct reads of `enforcement/adapters/**`; no `Protocol`/`ABC`/registry class found |
| 4 | `normalize_usage` is hand-written against Claude CLI's exact JSON shape (`usage.input_tokens`, `.output_tokens`, `.cache_creation_input_tokens`, `.cache_read_input_tokens`, `.output_tokens_details.thinking_tokens`, top-level `total_cost_usd`) | `claude_adapter.py:143-195` |
| 5 | Budget evaluator never reads `ases-usage/1` directly; it only accepts the aggregator's pre-computed `m3_input` shape | `evaluator.py:33-47`, `aggregator.py:179-186` |
| 6 | Aggregation scope enum supports only `work-unit`/`request` — no `provider`/`project`/`session`/`time-period` | `policy.py:3` (`SCOPES = ("work-unit", "request")`), `aggregator.py:41-51` |
| 7 | No correlation identifiers exist beyond `request_id`/`work_unit_id`/`provider_id` | grep of all 4 schemas + `validation.py`/`aggregator.py`/`decision.py`/`snapshot.py`: no `project_id`/`orchestration_id`/`session_id`/`execution_id` field anywhere |
| 8 | Evidence persistence has **no file lock, no atomic rename** — plain `open`/read/compare/write | `evidence.py:32-58` (`persist_json`); the only concurrency safeguard is a content-hash collision check, not a race-safety mechanism |
| 9 | Evidence integrity is hash-only, explicitly disclosed as not authenticity | `evidence.py:7-8` |
| 10 | Cost is `total_cost_usd` only — no currency field, no enforced USD-normalization rule in code | `usage.json:21`; README states the field name implies USD but nothing validates it |
| 11 | Aggregator dedups by `request_id` alone; conflict detection compares a tuple that includes `provider_id`, but `differing_fields()` (used to report *why* a conflict occurred) only inspects the 4 core + 2 optional metric fields, never `provider_id`/`work_unit_id`/`request_id` themselves | `aggregator.py:27-34` (`usage_signature` includes `provider_id`; `differing_fields` does not) — **independently found this session, not explicitly named in the prior report**; see `ARCHITECTURE_RISK_REGISTER.md` R-11 |
| 12 | Tests: 362 run, 361 passed, 1 skipped (pre-existing Windows-only test, unrelated), 0 failed | re-run this session: `tests` (218, 1 skip), `token_efficiency/tests` (81), `agent_provider_contract/tests` (37), `claude-cli/tests` (26) |

Finding #11 is a genuinely new observation versus the prior investigation (which
documented the conflict-quarantine mechanism but did not call out that a
cross-provider `request_id` collision would report an **empty** `differing_fields`
list — a diagnosability gap, not a correctness gap, since the record is still
correctly quarantined as `conflicted` either way). Carried into
`ARCHITECTURE_RISK_REGISTER.md` as R-11.

---

## 3. Architecture Gaps (summary; full detail in `USAGE_DATA_FLOW.md` and
`PROVIDER_ADAPTER_CONTRACT.md`)

| Gap | Current state | Blocks |
|---|---|---|
| G-A Adapter interface | One concrete class, no formal contract | A second adapter cannot be built against a known, testable contract |
| G-B Adapter registry/discovery | None in this repository | Dispatch-to-adapter is entirely the caller's (UO/DSH's) responsibility today — unverified who does it |
| G-C Correlation identifiers | Only `request_id`/`work_unit_id`/`provider_id` | Project/session/execution-level analytics and attribution (§9, §13) |
| G-D Concurrency safety | No lock, no atomic write | Two adapters/providers writing evidence concurrently can race |
| G-E Currency | USD-only by convention, not by field | Any provider billed in a non-USD currency |
| G-F Project-level budget | `scope` enum has no `project` member | Project-scoped governance reporting/budgets |
| G-G Delayed/async usage re-aggregation | Fully manual (re-run `agg_cli.py`/`cli.py`) | Billing reconciliation that arrives after the Work Unit admits |
| G-H "Many executions, one request_id" | Not modeled; would be `conflicted` and quarantined today | Retry/multi-call-per-request semantics (explicitly Class 4 if changed) |
| G-I Second provider proof | Zero real second adapters; DeepSeek/OpenAI field mappings are public-doc assumptions only | The "provider-independent" claim is unproven |
| G-J Governance-boundary wiring | No evidence UO's admission path consumes `ases-budget-decision/1` at all (DOC-CLAIM, `ases-uo-governance-integration/FINAL_AUDIT_REPORT.md` describes Task-Gate/scope admission only, not budget) | Budget decisions exist but are not demonstrably enforced anywhere outside this repository's own tests |

---

## 4. Target Architecture

### 4.1 System Context Diagram

```mermaid
flowchart TB
    Founder((Founder)) -- "policy, budget\ndecisions (FD-3..FD-9)" --> ASES
    subgraph ASES["ASES — usage governance (this repository)"]
        direction TB
        Contract["Agent Provider Contract\n(schemas + validation)"]
        Adapters["Provider Adapters\n(Claude CLI existing;\nDeepSeek/OpenAI PROPOSED)"]
        Pipeline["Aggregation / Evidence / Budget Evaluator"]
    end
    UO["Universal-Orchestrator\n(planning, DAG, scheduling,\nAdmission Gate, dispatch)"]
    H2["Harness²\n(agent execution runtime,\nprovider execution integration)"]
    DSH["DSH\n(agent execution/dev environment)"]
    Providers[("Claude CLI / DeepSeek API /\nOpenAI API / other")]

    UO -- "ases-exec-request/1" --> Adapters
    Adapters -- "invokes" --> Providers
    Providers -- "raw usage" --> Adapters
    Adapters -- "ases-usage/1" --> Pipeline
    Pipeline -- "ases-budget-decision/1" --> UO
    UO -- "Admission Gate decision" --> H2
    UO -. "dispatch (out of ASES scope)" .-> DSH
    H2 -. "execution identity, usage exposure\n(NOT INVESTIGATED this mission)" .-> Adapters
```

Trust/ownership boundaries shown explicitly:
- **ASES owns**: the contract, adapters, pipeline, and the decision it returns. ASES
  **never** calls Admission Gate or dispatch itself (restated, unchanged).
- **UO owns**: planning, DAG/Work-Unit lifecycle, scheduling, calling ASES for
  evaluation, Admission Gate, and enforcement.
- **Harness² owns**: execution runtime, provider execution integration, execution
  identity, usage exposure from execution.
- **DSH** remains the Agent execution/development environment per current
  architecture; not merged with UO or Harness².
- **USHE is out of scope** for this mission (not touched, not referenced beyond this
  statement).

### 4.2 Component Architecture Diagram (target, additive over §2)

```mermaid
flowchart TB
    subgraph Providers_box["Providers"]
        P1["Claude CLI adapter — EXISTING"]
        P2["DeepSeek adapter — PROPOSED (FD-8)"]
        P3["OpenAI adapter — PROPOSED (FD-8, if chosen)"]
    end
    subgraph Iface["ProviderAdapter interface — PROPOSED, Class 0/1"]
        IFACE["identity() -> ases-provider/1 [unchanged]\nexecute(request) -> ases-exec-result/1 [unchanged]\nnormalize_usage(raw) -> ases-usage/1|None [unchanged]\ncapture_raw_evidence(raw) -> ref [NEW, optional]"]
    end
    P1 --> IFACE
    P2 -.proposed.-> IFACE
    P3 -.proposed.-> IFACE
    IFACE --> CANON["Canonical Usage Layer\nases-usage/1 — UNCHANGED schema"]
    CANON --> CORR["Correlation envelope — PROPOSED, additive\n(project_id/orchestration_id/execution_id/session_id)"]
    CANON --> ING["Ingestion dispatcher — PROPOSED\n(registry lookup + lock + atomic write)"]
    CORR --> ING
    ING --> EVID["Evidence layer — evidence.py, HARDENED\n(file lock + atomic rename, PROPOSED)"]
    ING --> AGG["Aggregation — EXISTING dedup/conflict logic UNCHANGED\n+ optional scope dims: provider/project/time (PROPOSED)"]
    AGG --> GOV["Budget evaluator/decision — EXISTING, UNCHANGED\n+ optional named policy profiles, project budgets (PROPOSED, gated FD-4)"]
    GOV --> UOADM["Universal-Orchestrator Admission Gate\n(consumes ases-budget-decision/1 — EXISTING contract,\nWIRING GAP per §3 G-J)"]
```

### 4.3 Responsibility Matrix

| Responsibility | ASES | UO | Harness² | DSH |
|---|---|---|---|---|
| Provider-neutral usage contract (schema/validation) | **Owns** | consumes | n/a | n/a |
| Provider adapters (ASES-approved scope) | **Owns** (FD-3 **APPROVED: Hybrid** — registry location conditional on verified dispatch-owner, WU-A) | may dispatch to | provides execution integration that an adapter wraps | n/a |
| Usage aggregation / dedup / conflict quarantine | **Owns** | consumes result | n/a | n/a |
| Evidence + provenance | **Owns** | n/a | provides execution-identity inputs (NOT INVESTIGATED) | n/a |
| Budget policy + evaluation | **Owns** | consumes decision | n/a | n/a |
| Planning / DAG / Work Unit lifecycle | n/a | **Owns** | n/a | n/a |
| Scheduling / dispatch | n/a | **Owns** | n/a | n/a |
| Calling ASES evaluation | n/a | **Owns** | n/a | n/a |
| Admission Gate | **never** | **Owns** | n/a | n/a |
| Enforcement of budget/policy decisions | **never** | **Owns** | n/a | n/a |
| Agent execution runtime | n/a | n/a | **Owns** | n/a |
| Provider execution integration | n/a | n/a | **Owns** | n/a |
| Execution identity | n/a | n/a | **Owns** | n/a |
| Usage exposure from execution | n/a | n/a | **Owns** | n/a |
| Agent execution/development environment | n/a | n/a | n/a | **Owns** |

No cell in this matrix changes ASES's boundary: ASES still only returns an
evaluation decision and never performs admission or dispatch (Constitution Điều 7;
mission §3 System Boundaries).

### 4.4 Usage Data Flow, Adapter Lifecycle, Aggregation/Evidence Flow, Budget
Evaluation Flow, Failure Handling Flow

Detailed diagrams for these five flows are in `USAGE_DATA_FLOW.md` §2–§4 (usage data
flow, aggregation/evidence flow) and `PROVIDER_ADAPTER_CONTRACT.md` §5 (adapter
lifecycle) and `ARCHITECTURE_RISK_REGISTER.md` §2 (failure handling flow), to avoid
duplicating the same diagram across files with any risk of drift. The budget
evaluation flow is unchanged from the current, accepted implementation and is shown
in §2 above (`POL --> EVL --> DEC`); no new budget flow is proposed beyond the
optional project-scope extension named in §4.2 (gated on FD-4).

---

## 5. Option A vs Option B

### Option A — Minimal Additive Architecture (RECOMMENDED)

Introduce exactly: (1) a structural `ProviderAdapter` Protocol that the existing
`ClaudeCliAdapter` already satisfies with zero code changes; (2) an optional
`correlation` object on `ases-usage/1`, never consulted by dedup/aggregation/budget
logic; (3) file-lock + atomic-rename hardening inside `evidence.persist_json`,
preserving its exact return contract; (4) one real second adapter built against a
provider's actually-inspected raw output. No schema-required-field change, no enum
narrowing, no dedup/identity semantic change, no new runtime service, no database.

### Option B — Expanded Provider Platform Architecture (NOT RECOMMENDED now)

A general-purpose adapter/plugin platform: a dynamic plugin-loading registry,
pluggable normalizers with a transformation DSL, a database-backed evidence store
(SQLite/Postgres) replacing the file-based evidence layer, a long-running ingestion
service all adapters talk to over IPC/HTTP, and a generic multi-dimensional
analytics/forecasting engine built ahead of having more than one real provider.

### Comparison

| Axis | Option A | Option B |
|---|---|---|
| Complexity | Low — stdlib-only, additive | High — new runtime service, new storage engine, plugin DSL |
| Compatibility with M1–M5 | Full; 362 tests pass unmodified | At risk; a storage-shape change (file→DB) requires a migration and a new regression proof against the existing evidence contract |
| Implementation cost | Small, incremental, each item independently shippable | Large; requires standing up and operating new infrastructure before any second provider exists |
| Maintenance | Low — same file-based model, same stdlib discipline | High — a new service to patch/monitor/secure, a plugin API surface to version |
| Reliability | File lock + atomic rename closes the one real, named concurrency gap at today's workload | A new service introduces its own availability/failure mode not present today |
| Scalability | Sufficient for "several adapters, disjoint evidence files" — today's realistic near-term workload | Only pays off once multi-dimension analytics volume is large enough to need `GROUP BY`-style queries — not evidenced today |
| Governance impact | None — ASES/UO/Harness²/DSH boundaries unchanged; every change stays inside ASES's existing responsibilities | Risk of boundary creep — a plugin platform and a standing ingestion service start to look like new infrastructure/orchestration, which the directive explicitly forbids introducing |
| Migration risk | Low — additive fields/enum members, old callers unaffected | High — storage-shape change, new dependency, new operational surface |

**Recommendation: Option A.** Two real adapters (Claude CLI + one Founder-chosen
second provider) have not yet proven that even Option A's correlation/scope
extensions are needed at volume; Option B would build generalized infrastructure for
a problem that is not yet evidenced by any real workload. This matches the
Constitution's Điều 7 Architecture Integrity rule ("không tạo abstraction... không
có nhu cầu rõ ràng") and the mission's own instruction not to build a general
plugin platform before two providers justify it.

---

## 6. Provider Adapter Design (summary)

See `PROVIDER_ADAPTER_CONTRACT.md` for the full contract. Summary: a structural
`ProviderAdapter` Protocol (`identity`, `is_available`, `execute`,
`normalize_usage`, plus a new optional `capture_raw_evidence`) that the existing
`ClaudeCliAdapter` satisfies today with zero code changes (Class 0). A registry is a
simple `{provider_id: ProviderAdapter}` mapping; **where it lives organizationally
(ASES vs. UO/DSH) is FD-3 — APPROVED as Option C (Hybrid), WU-A, 2026-12-15: ASES
ships the interface/adapters, registry ownership belongs to whichever system is
verified to be the actual execution-dispatch owner — not assumed to be UO without
architectural evidence; that verification itself is NOT YET PERFORMED.**

---

## 7. Usage Contract and Schema Compatibility (summary)

See `USAGE_DATA_FLOW.md` §1 for the full field-by-field classification. Summary:
`ases-usage/1` is not changed. The only proposed addition is an optional,
non-identity `correlation` object, which the schema's existing
`additionalProperties: true` (`usage.json:8`) already permits without a version
bump — classified **Additive / Class 1**, not Breaking.

---

## 8. Identity, Correlation and Aggregation (summary)

See `USAGE_DATA_FLOW.md` §2–§4. Summary: `request_id` remains the sole dedup/identity
key (never assume 1 request_id = 1 execution; FD-5 **APPROVED: Option A — preserve
current semantics, WU-A**); the proposed
`correlation` block is excluded from the dedup/conflict comparison (`usage_signature`),
so it cannot create a new false-dedup or false-conflict case.

---

## 9. Budget and Currency (summary)

See `FOUNDER_DECISION_REGISTER.md` FD-7 — **APPROVED: Option B, WU-A, 2026-12-15.**
Summary: `total_cost_usd` is kept exactly as the existing contract (normalized
USD, never renamed/retyped); an optional, additive `cost_currency` field is
approved to be added (not yet implemented), with exchange-rate
source/timestamp/convention still to be defined before any non-USD
normalization is trusted.

---

## 10. Second Provider Recommendation (summary)

See `FOUNDER_DECISION_REGISTER.md` FD-8 — **APPROVED: DeepSeek, WU-A,
2026-12-15** (provider-selection only, not implementation authorization). WU-A
additionally investigated and distinguished the existing Hermes DeepSeek
provider integration (`~/.hermes/hermes-agent/plugins/model-providers/deepseek/`)
from the still-unbuilt, separate ASES-specific DeepSeek `ProviderAdapter` — see
the FD-8 addendum in `FOUNDER_DECISION_REGISTER.md` for the full investigation
and remaining integration gaps. The adapter must still be built against
DeepSeek's actually-inspected raw API response (not the public-doc field names
assumed in §4's capability matrix, which remain ASSUMPTION/EXTERNAL and
unverified in this repository), and no paid API call or adapter build is
authorized by FD-8 or by WU-A.

---

## 11. Security and Reliability (summary)

See `ARCHITECTURE_RISK_REGISTER.md` for the full risk list and disposition table
(Accept/Reject/Quarantine/Retry/Defer/Alert per failure scenario). Summary: no
secrets were read or handled in this investigation; evidence integrity remains
hash-only (not authenticity); the one new structural risk this session
independently found is R-11 (cross-provider `request_id` collision produces an
empty `differing_fields` diagnostic even though the record is still correctly
quarantined).

---

## 12. Reporting and Future Capabilities

| Capability | Dependency before build | Priority |
|---|---|---|
| Historical token/cost analytics over existing durable evidence | None beyond read access to `~/.ases/evidence` | Near-term, low complexity |
| Provider/model cost comparison | At least one additional real adapter | Near-term, gated on a second adapter existing |
| Work-Unit usage reporting | Already possible today (`scope=work-unit`) | Already available; a presentation layer only |
| Project-level usage analysis | Correlation envelope populated **and** re-validated against an authoritative record (never self-reported) | Gated on FD-4 |
| Budget utilization / simple trend projection | Sufficient historical `ases-budget-decision/1` volume | Conditional; simple trend only, not ML |
| Usage anomaly detection | Multi-provider history large enough to define "normal" | **Not recommended now** — no such history exists |
| Pre-execution cost simulation | A pricing table + estimated-token model (new component); must be labeled `source=estimated` | Conditional, later |
| Provider efficiency analysis (cost per useful output) | A quality signal from outside ASES (Harness²/UO) | Crosses ASES's defined responsibility boundary — requires its own Founder decision, not assumed here |

No forecasting/anomaly-detection capability is recommended for near-term
implementation; both require history this platform does not yet have.

---

## 13. Cross-References

- `PROVIDER_ADAPTER_CONTRACT.md` — full adapter protocol, lifecycle, registration,
  version compatibility.
- `USAGE_DATA_FLOW.md` — schema field classification, correlation design,
  aggregation/dedup/evidence flow diagrams.
- `FOUNDER_DECISION_REGISTER.md` — FD-3 through FD-9, each fully dossiered.
- `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` — Work Unit breakdown.
- `ARCHITECTURE_RISK_REGISTER.md` — failure/security disposition table and the
  unresolved-assumption inventory.
- `MILESTONE_COMPLETION_REPORT.md` — mission completion evidence, G1–G11 quality
  gates, final verdict.

## 14. Scope Control Statement

No source file, schema, contract, hook, or Hermes/provider config was modified to
produce this document set. The only files created by this mission are the seven
files under this folder. `git status --short` before and after is identical except
for this new folder (see `MILESTONE_COMPLETION_REPORT.md` §7).

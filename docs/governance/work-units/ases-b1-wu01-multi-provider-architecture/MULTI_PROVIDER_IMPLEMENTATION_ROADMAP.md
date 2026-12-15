# MULTI-PROVIDER IMPLEMENTATION ROADMAP — ASES-B1-WU01

## WU-A update (2026-12-15)

FD-3 through FD-9 are now **APPROVED** by the Founder (see
`FOUNDER_DECISION_REGISTER.md`), recorded via Work Unit **WU-A**, which is
**AUTHORIZED and now executed** (decision-recording only — no code). **WU-B
through WU-H remain explicitly NOT AUTHORIZED.** Approval of the underlying
architecture decisions does not authorize any implementation Work Unit;
completing WU-A does not automatically authorize the next one (FD-9). Each
Work Unit below still requires its own, separate, explicit Founder
authorization before it may start.

## Sequencing

```
WU-A (Architecture Approval)
  -> WU-B (ProviderAdapter interface, Class 0/1)
  -> WU-C (Evidence concurrency hardening, Class 1/2)   [independent of WU-B]
  -> WU-D (Correlation envelope, Class 1)                [depends on WU-B]
  -> WU-E (Second provider adapter POC, FD-8 dependent)  [depends on WU-B, WU-C]
  -> WU-F (Governance reporting over existing evidence)  [depends on WU-C]
  -> WU-G (Project-level budget, FD-4 gated)             [depends on WU-D + Founder-approved re-validation safeguard]
  -> WU-H (UO admission-gate wiring to ases-budget-decision/1) [separate repository, FD-3 dependent]
```

---

### WU-A — Architecture Approval — **FOUNDER ACCEPTED / CLOSED 2026-12-15** (original architecture-design verdict was READY WITH DISCLOSED CONDITIONS; FD-3 through FD-9 decision-recording then completed; see `MILESTONE_COMPLETION_REPORT.md` for the Founder closure record and the disclosed conditions carried forward, not removed)

- **Objective**: Founder reviews and decides FD-3 through FD-9; selects Option A or
  B (recommended: A).
- **Scope**: Decision-making only; no code.
- **Out of scope**: Everything below.
- **Dependencies**: None.
- **Files/modules**: None (documentation only — `FOUNDER_DECISION_REGISTER.md`,
  this roadmap, `ARCHITECTURE_RISK_REGISTER.md`, `MULTI_PROVIDER_ARCHITECTURE.md`
  updated to record the decisions; no source/schema/config file touched).
- **Acceptance criteria**: Each FD-3..FD-9 has a recorded Founder response in
  `FOUNDER_DECISION_REGISTER.md` — **MET**: all seven carry an explicit
  `APPROVED (...)` decision status, an `Implementation status` separating the
  decision from any code change, and named conditions/prerequisites.
- **Test strategy**: N/A (no code changed; governance/documentation consistency
  checked manually — see the WU-A completion report).
- **Governance gates**: G10 Founder Decision Readiness (Constitution's quality-
  gate framing); Founder Acceptance of this specific recording is still a
  separate, later act (Constitution Điều 31) from the decisions themselves being
  recorded accurately.
- **Risks**: None — this was the control point every other Work Unit depends on.
- **Rollback**: Revert the governance documents to their pre-WU-A content (all
  prior text preserved in git history of this session's writes, though not yet
  committed).

---

### WU-B — `ProviderAdapter` Contract/Interface Implementation — **FOUNDER ACCEPTED / CLOSED 2026-12-15** (governance scope gap remediated via `CHANGE_REQUEST-WU-B-SCOPE.md` §8; implementation + test evidence preserved, not reopened)

- **Objective**: Introduce the `ProviderAdapter` Protocol (`PROVIDER_ADAPTER_CONTRACT.md`
  §2) as actual code; prove `ClaudeCliAdapter` satisfies it with zero changes.
- **Scope**: New interface module under `enforcement/adapters/agent_provider_contract/`
  (by analogy with existing schema/validation placement); a `isinstance`-style or
  `typing.Protocol`-based structural conformance test for `ClaudeCliAdapter`.
- **Out of scope**: Any registry (FD-3 is now APPROVED as Hybrid, but the actual
  dispatch owner must still be verified before any registry — not just the
  interface — is implemented; the interface itself is registry-ownership-neutral
  and not blocked by this); any change to `ClaudeCliAdapter`'s existing methods.
- **Dependencies**: WU-A (FD-3 does not block this — the interface itself is
  ownership-neutral; only the registry is gated on FD-3).
- **Files/modules expected**: `enforcement/adapters/agent_provider_contract/provider_adapter.py`
  (new); no change to `claude_adapter.py`.
- **Acceptance criteria**: Existing 26 Claude CLI tests pass unmodified; a new test
  proves `ClaudeCliAdapter` satisfies the Protocol; no schema file changes.
- **Test strategy**: Unit (Protocol conformance check), regression (full existing
  suite, 362 tests, unmodified).
- **Governance gates**: G3 Backward Compatibility, G4 Provider Neutrality.
- **Risks**: Low (Class 0/1).
- **Rollback**: Delete the new interface file; no other file depends on it yet.

---

### WU-C — Evidence Concurrency Hardening — **FOUNDER ACCEPTED WITH CONDITIONS / CLOSED 2026-12-15** (governance scope gap remediated via `CHANGE_REQUEST-WU-C-SCOPE.md` §8; implemented and tested; a subsequent read-only verification found JSON/`.sha256` pair-transactionality and reader/writer mutual exclusion are NOT guaranteed — disclosed as a Founder-accepted condition, not reopened for implementation)

- **Objective**: Add file-lock + atomic-rename to `evidence.persist_json`
  (`USAGE_DATA_FLOW.md` §4.3, Option A+B), preserving its exact return contract.
- **Scope**: `enforcement/adapters/token_efficiency/evidence.py` internal write
  path only.
- **Out of scope**: Any change to the evidence file format, `.sha256` sidecar
  format, or `load_json` behavior; no database migration (Option C/D rejected).
- **Dependencies**: None (independent of WU-B).
- **Files/modules expected**: `enforcement/adapters/token_efficiency/evidence.py`
  (modified internally); `tests/test_persistence.py` (new adversarial concurrent-
  writer tests added, existing tests unmodified).
- **Acceptance criteria**: Existing `test_persistence.py` (including
  `test_two_process_retrieval`) passes unmodified; new tests prove two concurrent
  writers to the same and to colliding evidence names never corrupt either file;
  `persist_json`'s return value and file format are byte-identical to today for the
  single-writer case.
- **Test strategy**: Integration (adversarial, real concurrent processes/threads,
  cross-platform if feasible — Windows file locking differs from POSIX `flock`,
  disclosed limitation in the prior investigation).
- **Governance gates**: G6 Aggregation Reliability, G8 Security and Evidence.
- **Risks**: Medium — lock semantics must be proven cross-platform (this
  repository's adapters run under both PowerShell/Windows and this session's
  Linux/WSL environment).
- **Rollback**: Revert to the current plain-write implementation; no data format
  change to undo.

---

### WU-D — Correlation Envelope — **FOUNDER ACCEPTED / CLOSED 2026-12-15** (implemented after `CHANGE_REQUEST-WU-D-SCOPE.md` §10 Approved; 11 new regression tests added, 0 removed/modified, full suite 391 ran/390 passed/1 skipped/0 failed, independently re-verified in a dedicated read-only verification pass; implementation + test evidence preserved, not reopened)

- **Objective**: Add the optional `correlation` object to `ases-usage/1`
  (`USAGE_DATA_FLOW.md` §3.2), proven to be ignored by dedup/aggregation/evaluation.
- **Scope**: Schema README/documentation update (the JSON Schema itself needs no
  change, since `additionalProperties: true` already permits it); adapters that
  choose to populate it.
- **Out of scope**: Any new aggregation scope that reads `correlation` fields (that
  is WU-G, gated on FD-4); any identity/dedup semantic change (FD-5 rejected
  scope).
- **Dependencies**: WU-B (adapters populate `correlation` via the interface's
  normalize path, though technically independent at the schema level).
- **Files/modules expected**: `enforcement/adapters/agent_provider_contract/README.md`
  (documentation of the new optional field); new regression tests proving
  `usage_signature`/`resolve_request`/`evaluate` ignore `correlation` when present.
- **Acceptance criteria**: Full existing 362-test suite passes unmodified with the
  field entirely absent from all fixtures; new tests prove the field is ignored
  when present.
- **Test strategy**: Unit + regression.
- **Governance gates**: G3 Backward Compatibility, G5 Identity Integrity.
- **Risks**: Low (`MULTI_PROVIDER_ARCHITECTURE.md` §5 Option A row for this item).
- **Rollback**: Stop emitting the field; old records with it still validate
  (unknown-but-allowed).

---

### WU-E — Second Provider Adapter Proof-of-Concept — **CR-WU-E-SCOPE APPROVED WITH CONDITIONS 2026-12-15; IMPLEMENTATION NOT YET AUTHORIZED** (five preparatory decisions recorded in `CHANGE_REQUEST-WU-E-SCOPE.md` §11: durable-evidence copy approved in principle, target path undecided; 4 additional API calls approved but gated closed until authoritative pricing + a cost ceiling are verified; file scope approved as presented but still outside `CURRENT_TASK.md`'s allowed paths, a separate scope amendment is required before any write; `cache_read_input_tokens` chosen as canonical with conflict detection; DeepSeek Flash included in scope but its usage schema remains explicitly UNVERIFIED, not to be claimed as confirmed)

- **Objective**: Build one real ASES `ProviderAdapter` for **DeepSeek** (FD-8,
  APPROVED, WU-A) against that provider's **actually captured** raw output — not
  the ASSUMPTION/EXTERNAL field mappings in this design — proving the
  `ProviderAdapter` interface and `ases-usage/1` schema genuinely generalize.
- **Scope**: One new adapter module under `enforcement/adapters/<provider>/`,
  mirroring `claude-cli/`'s structure; a one-time, Founder-approved, budgeted real
  API call to capture a raw response sample (explicitly NOT authorized by this
  design document or by WU-A — mission §6.W6/§13 prohibition on unapproved spend;
  FD-8's own text: "No paid API expenditure is authorized by FD-8"). Per the
  Founder's WU-A steering on reuse: do **not** install, recreate, or duplicate
  the existing Hermes DeepSeek provider integration
  (`~/.hermes/hermes-agent/plugins/model-providers/deepseek/`, investigated and
  documented in `FOUNDER_DECISION_REGISTER.md` FD-8 addendum); this adapter is a
  **separate ASES-side integration responsibility**, though it should reuse the
  same credential/connectivity convention (`DEEPSEEK_API_KEY`,
  `https://api.deepseek.com/v1`) rather than provisioning a duplicate credential
  path.
- **Out of scope**: Any change to the shared validator/aggregator/evaluator;
  currency handling beyond what FD-7 resolves (Option B — optional `cost_currency`,
  `total_cost_usd` stays normalized-USD-only); any modification to the existing
  Hermes DeepSeek provider plugin.
- **Dependencies**: WU-A (FD-8 provider choice confirmed — **MET**, DeepSeek
  APPROVED), WU-B (interface exists to build against — still NOT AUTHORIZED),
  separate Founder budget approval for the real API call(s) — still required and
  not granted by FD-8 or WU-A.
- **Remaining integration gaps (recorded in WU-A, FD-8 addendum, carried here)**:
  no raw DeepSeek response captured/inspected in this repository; no cost-field
  behavior known; no streaming/retry behavior known; whether the adapter calls
  DeepSeek directly or observes usage through Hermes's existing routing layer is
  an open WU-E design question, not pre-decided.
- **Files/modules expected**: `enforcement/adapters/deepseek-api/` (new,
  provisional name), its own README, tests, and `normalize_usage` implementation.
- **Acceptance criteria**: Adapter's `normalize_usage` passes `validate_usage` on
  real captured responses; success/failure/timeout/interrupt/partial/unavailable
  paths each tested, mirroring the Claude adapter's existing 26-test coverage;
  never fabricates a missing value (same coerce-or-null discipline).
- **Test strategy**: Unit + integration + adversarial (malformed/partial responses).
- **Governance gates**: G4 Provider Neutrality, G7 Budget Correctness, G8 Security.
- **Risks**: Real external API dependency; must not leak credentials into logs or
  evidence.
- **Rollback**: Remove the new adapter directory; no shared code depends on it.

---

### WU-F — Governance Reporting Presentation Layer — **NOT AUTHORIZED**

- **Objective**: Read-only presentation over existing durable evidence: historical
  token/cost totals, provider/model cost comparison (once WU-E exists),
  ALLOW/WARN/BLOCK summaries (`MULTI_PROVIDER_ARCHITECTURE.md` §12, items 1/2/9/10).
- **Scope**: A reporting script/CLI that reads `~/.ases/evidence/**` and existing
  `ases-budget-decision/1`/`ases-usage-aggregate/1` records; no new write path.
- **Out of scope**: Forecasting, anomaly detection (explicitly deferred, no
  evidenced need).
- **Dependencies**: WU-C (benefits from hardened evidence, not strictly blocking
  since it is read-only).
- **Files/modules expected**: New reporting module, read-only.
- **Acceptance criteria**: Report output matches a hand-computed total from the
  same evidence files for a known fixture set.
- **Test strategy**: Unit (fixture-based).
- **Governance gates**: G8 Security and Evidence (no secrets surfaced).
- **Risks**: Low — read-only.
- **Rollback**: Delete the reporting module.

---

### WU-G — Project-Level Budget (conditional, gated) — **NOT AUTHORIZED, BLOCKED**

- **FD-4 status (WU-A update)**: Project-Level Budget is **APPROVED as the target
  architecture** (Option B) — this is a decision about what the platform should
  eventually look like, **not** an activation. This Work Unit remains explicitly
  **BLOCKED** until its prerequisites are independently satisfied (below), not
  merely because the Founder has not yet scheduled it.
- **Objective**: Implement `scope.scope = "project"` aggregation/budget, **only**
  together with the correlation re-validation safeguard (FD-4).
- **Scope**: New `"project"` enum member in `policy.py`/`aggregator.py`/`snapshot.py`;
  a re-derivation check against an authoritative project-assignment record.
- **Out of scope**: Trusting a self-reported `correlation.project_id` without
  re-validation (explicitly rejected).
- **Dependencies**: WU-D (correlation envelope must exist); **and** a
  Founder-approved, implemented authoritative source for project assignment — does
  not exist anywhere in this repository today and is its own prerequisite design
  item, not assumed solved by this roadmap.
- **Files/modules expected**: `policy.py`, `aggregator.py`, `snapshot.py` (new enum
  member, additive); a new re-validation module.
- **Acceptance criteria**: Old `"work-unit"`/`"request"` scope behavior
  byte-identical (existing 81 tests pass unmodified); new tests include an
  adversarial mismatching/spoofed `project_id` that must fail closed (never
  `ALLOW`).
- **Test strategy**: Unit + regression + security (adversarial re-validation
  bypass attempt).
- **Governance gates**: G2 Responsibility Boundaries, G7 Budget Correctness.
- **Risks**: High if the re-validation safeguard is skipped — explicitly this
  Work Unit's hard precondition.
- **Rollback**: Remove the new enum member and re-validation module; no old data
  affected.

---

### WU-H — Universal-Orchestrator Admission-Gate Wiring (separate repository) — **NOT AUTHORIZED, requires its own, separate authorization in the UO repository**

- **Objective**: Close the confirmed gap that no evidence in this repository shows
  UO's admission path consuming `ases-budget-decision/1`
  (`MULTI_PROVIDER_ARCHITECTURE.md` §3 gap G-J).
- **Scope**: Entirely inside the Universal-Orchestrator repository — **not this
  repository**, and not touched by this mission (mission §2 System Boundaries:
  "USHE là hệ thống riêng... không mở rộng phạm vi sang USHE"; analogous boundary
  applies to UO here — ASES documents the stable contract it already exposes,
  it does not implement UO's consumption of it).
- **Out of scope**: Any ASES-side change — the contract ASES exposes
  (`ases-budget-decision/1` + `evidence.py` + `evaluator.evaluate`) is already
  stable and sufficient (`MULTI_PROVIDER_ARCHITECTURE.md` §14.1 cross-reference).
- **Dependencies**: FD-3 (registry ownership — APPROVED as Hybrid, WU-A) if UO is
  confirmed, via the still-required dispatch-owner verification, to be where the
  adapter registry ends up living. That verification has not been performed —
  WU-A approved the *ownership model* (Hybrid), not a finding that UO *is* the
  dispatch owner.
- **Files/modules expected**: Universal-Orchestrator's own `GovernedPipeline`/
  `AsesGovernanceGate`-equivalent dispatch code (DOC-CLAIM reference only — not
  opened this session).
- **Acceptance criteria**: Out of this mission's evidence scope; a future UO-side
  Work Unit must define its own.
- **Test strategy**: Out of scope here.
- **Governance gates**: G2 Responsibility Boundaries (ASES does not implement this).
- **Risks**: Named here so it is not forgotten, not because ASES will act on it.
- **Rollback**: N/A (not an ASES-side change).

---

## Distinguishing Phases (per mission §10 requirement)

| Phase | Work Units |
|---|---|
| Architecture approval | WU-A |
| Contract/interface implementation | WU-B |
| Persistence hardening | WU-C |
| Correlation | WU-D |
| Second provider POC | WU-E |
| Reporting | WU-F |
| Multi-provider integration (conditional) | WU-G |
| Cross-repository integration (not ASES-side) | WU-H |

No Work Unit above (WU-B through WU-H) is started, authorized, or implied as
started by this document or by WU-A's completion. WU-A itself is the only
authorized and executed Work Unit as of 2026-12-15.

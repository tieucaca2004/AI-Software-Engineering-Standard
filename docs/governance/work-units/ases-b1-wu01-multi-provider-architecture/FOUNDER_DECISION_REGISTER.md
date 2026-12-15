# FOUNDER DECISION REGISTER — ASES-B1-WU01

## WU-A update (2026-12-15) — Founder decisions recorded

FD-3 through FD-9 were **explicitly decided by the Founder** in the WU-A directive
("ASES-B1-WU-A — Architecture Approval & Decision Recording", Founder authorization
FD-9 = WU-A ONLY). The entries below are updated to record those decisions exactly
as given. This is **recording a Founder decision already made**, not AI
self-approval — Constitution Điều 2.3 ("AI không có quyền tự phê duyệt công việc
của mình") is honored because no option, threshold, or scope choice below was
selected by this session; every choice quoted is the Founder's own stated text.
Each entry below now separates **Decision status** (the Founder's choice — settled)
from **Implementation status** (always `NOT IMPLEMENTED` in WU-A; no code, schema,
or config changed by this Work Unit) and lists explicit conditions/prerequisites
that must hold before implementation.

**Terminology disambiguation** (a documentation inconsistency resolved in WU-A):
this register's per-FD "(a)/(b)/(c)" choices are now also called "Option A/B/C" by
the Founder's directive. This is a **different axis** from
`MULTI_PROVIDER_ARCHITECTURE.md` §5's top-level "Option A (Minimal Additive) vs
Option B (Expanded Platform)" architecture-style comparison — the two must not be
conflated. Everywhere below, "FD-n Option X" refers only to that FD's own
lettered choice; the architecture-style Option A/B is referenced explicitly by
name where relevant.

## Continuity note: FD-1 and FD-2 (not in this mission's scope, cited for context only)

| ID | Question | Status | Evidence |
|---|---|---|---|
| FD-1 | Resolve the B0/Token-Efficiency acceptance discrepancy | **Resolved** (outside this mission) | `docs/governance/work-units/token-efficiency-m1-m5-acceptance/APPROVED_DECISIONS.md:DEC-001/DEC-002` (2026-12-14): Token Efficiency M1-M5 is Founder-Accepted, explicitly distinct from ASES Core B0 |
| FD-2 | Confirm `ases_gate.py check` returning `BLOCKED (TASK_CHANGED_FILES_MISSING)` for a read-only, no-`--changed-files` run is expected behavior, not a defect | **CONFIRMED** (technical verification, not a Founder business decision) | Re-run this session: `python scripts/ases_gate.py check --project-root .` → same `BLOCKED (TASK_CHANGED_FILES_MISSING)` result, matching the gate's documented fail-closed design when no changed-file evidence is supplied |

This register's substantive scope is **FD-3 through FD-9**, per this mission's
directive.

---

## FD-3 — Adapter and Registry Ownership

- **Current state**: No `ProviderAdapter` interface and no registry exist anywhere
  in this repository (`PROVIDER_ADAPTER_CONTRACT.md` §1, §9). `ClaudeCliAdapter` is
  invoked only by its own tests; no production caller in this repository dispatches
  to it.
- **Problem statement**: If/when a formal adapter interface and a provider registry
  are built, which system owns them — ASES, or Universal-Orchestrator (the system
  that would actually decide which adapter to invoke for a Work Unit)?
- **Available choices**:
  - (a) **ASES-owned registry**: ASES exposes a lookup/dispatch function; UO/DSH ask
    ASES "give me the adapter for provider X," and ASES constructs/holds adapter
    instances.
  - (b) **Caller-owned registry**: UO/DSH construct and hold adapters directly,
    calling only the `ProviderAdapter` Protocol methods; ASES defines the interface
    and ships the concrete adapter *implementations* but never holds the registry
    itself.
  - (c) **Hybrid**: ASES ships the interface + concrete adapters as a library; a
    thin, separately-owned registry lives in whichever system actually dispatches
    execution requests today (unverified which system that is, in this
    repository — `PROVIDER_ADAPTER_CONTRACT.md` §1).
- **Technical consequences**: (a) keeps all adapter code and dispatch inside ASES's
  existing module boundary (`enforcement/adapters/`) but risks ASES creeping toward
  being a dispatcher, which §3 of the mission explicitly forbids ("ASES trả về
  evaluation decision; không tự thực hiện admission hoặc dispatch"). (b)/(c) keep
  ASES strictly to "defines the contract + ships adapters," consistent with the
  System Boundaries section, but require Universal-Orchestrator (a separate
  repository, not opened or audited in this mission) to actually build the
  registry — unverified whether UO's current architecture has a natural home for
  this.
- **Governance consequences**: Choice (a) is the one most likely to blur the
  ASES/UO boundary this mission is required to preserve; choices (b)/(c) require a
  companion Work Unit in the UO repository, outside this mission's scope.
- **Backward compatibility**: None of the three choices requires any change to
  `ClaudeCliAdapter`'s existing code or tests — this decision is purely
  organizational/ownership, not a schema or interface-shape decision (that part is
  already designed, Class 0/1, in `PROVIDER_ADAPTER_CONTRACT.md`).
- **Risks**: Building a registry inside ASES without this decision risks building
  the wrong thing (a de facto dispatcher) that must later be torn out or relocated.
- **Founder decision (WU-A, recorded verbatim)**: **Option C — HYBRID.**
  - ASES defines `ProviderAdapter` interfaces and concrete adapter contracts.
  - Provider registry ownership belongs to the actual execution-dispatch owner.
  - The actual dispatch ownership must be **verified** before implementation.
  - ASES must not become an execution dispatcher.
  - Ownership must **not** be assumed to be UO without architectural evidence —
    this corrects the prior recommendation's "(most likely UO)" language below,
    which is now withdrawn as an assumption and must not be treated as a finding.
- **Reasoning**: Preserves the mission's explicit, non-negotiable rule that ASES
  never performs admission or dispatch; a registry that decides "which adapter
  executes" is dispatch-adjacent. This prior report's own reasoning (below,
  preserved for history) already pointed toward (b)/(c); the Founder's choice of
  Hybrid (C) additionally makes explicit that dispatch-owner verification is a
  precondition, not an assumption.
- *(superseded, kept for history)* Prior recommendation text: "(b) or (c) — ASES
  ships the interface and concrete adapters; the registry/dispatch responsibility
  stays with whichever system already owns 'decide which adapter runs this Work
  Unit' (most likely UO, per the mission's own System Boundaries). This is a
  recommendation, not a decision." — **the parenthetical "(most likely UO)" is
  explicitly NOT part of the Founder's decision and must not be implemented on
  that assumption.**
- **Evidence**: `PROVIDER_ADAPTER_CONTRACT.md` §1, §9; mission §3 System
  Boundaries ("ASES trả về evaluation decision; không tự thực hiện admission hoặc
  dispatch"); Founder directive "ASES-B1-WU-A — Architecture Approval & Decision
  Recording" §3 FD-3.
- **Decision status**: **APPROVED (Option C — Hybrid), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED.** No `ProviderAdapter` interface,
  adapter contract, or registry was created or modified by WU-A.
- **Conditions/prerequisites before implementation**: (1) identify, with
  architectural evidence (not assumption), which system actually dispatches
  execution requests today; (2) confirm that system can host a registry without
  ASES ever performing admission/dispatch itself; (3) only then does WU-B
  (interface) and any registry Work Unit become eligible for scheduling —
  WU-B itself (the interface alone) does not require (1)/(2) to be resolved first,
  since the interface is registry-ownership-neutral (`PROVIDER_ADAPTER_CONTRACT.md`
  §9), but **any registry implementation does**.
- **Documents reflecting this decision**: `MULTI_PROVIDER_ARCHITECTURE.md` §4.2,
  §4.3 (updated, WU-A); `PROVIDER_ADAPTER_CONTRACT.md` §9 (updated, WU-A);
  `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` WU-B (dependency note updated, WU-A).
- **Future Work Units affected**: WU-B (interface only, not gated), any future
  "registry implementation" Work Unit (gated on dispatch-owner verification),
  WU-H (UO-side wiring, separate repository).

---

## FD-4 — Project-Level Budget

- **Current state**: `policy.py:3` (`SCOPES = ("work-unit", "request")`) and
  `aggregator.py:41-51` support only two scopes; no `project` scope, no
  `project_id` field exists anywhere (`USAGE_DATA_FLOW.md` §1, §3.2).
- **Problem statement**: Should a `"project"` aggregation/budget scope be
  implemented now, or deferred until correlation metadata (`correlation.project_id`)
  can be independently re-validated against an authoritative record?
- **Available choices**:
  - (a) Implement now, trusting `correlation.project_id` as self-reported by the
    caller.
  - (b) Implement only once a re-derivation/re-validation safeguard exists (the
    project assignment is checked against an authoritative Work Unit record, never
    trusted at face value from the usage record itself).
  - (c) Defer entirely; no project-level budget in this phase.
- **Technical consequences**: (a) is a genuine governance-integrity risk — a
  self-reported `project_id` used to scope a BLOCK/ALLOW budget decision could be
  spoofed or simply wrong, silently misattributing spend or evading a project's
  budget ceiling. (b) requires an authoritative source of "what project is this
  Work Unit actually in" to exist and be queryable — not currently modeled anywhere
  in this repository. (c) costs nothing but defers the capability.
- **Governance consequences**: (a) would let a usage record's own self-declared
  field drive a BLOCK/ALLOW decision without independent verification — this
  mirrors a documented anti-pattern (skill guidance O.5/O.6: "declaration ≠
  authorization") and would weaken the evaluator's "never a false ALLOW" guarantee
  by extension (even though `evaluator.py` itself is unchanged, the *input* it
  trusts would no longer be trustworthy).
- **Backward compatibility**: Adding `"project"` as a new `scope.scope` enum member
  is additive (Class 1) by itself; it is the trust model behind the grouping key
  that determines whether the overall capability is safe to ship.
- **Risks**: Shipping (a) is the single highest-risk item in this entire design
  (`ARCHITECTURE_RISK_REGISTER.md` R-1).
- **Founder decision (WU-A, recorded verbatim)**: **Option B.**
  - Project-Level Budget **is the selected target architecture.**
  - Do **not** activate or implement Project-Level Budget until an authoritative
    Work-Unit-to-Project mapping source exists.
  - Revalidate the mapping before aggregation and budget evaluation.
  - Never trust self-reported `correlation.project_id` as authoritative.
  - **Fail closed** if authoritative mapping cannot be verified.
  - This is documented as an **implementation prerequisite, not an already
    satisfied capability.**
- **Reasoning**: Matches this report's own prior recommendation (b) — "implement
  only together with the re-validation safeguard" — the Founder's Option B
  selection makes Project-Level Budget the approved **target**, while keeping
  the exact same non-negotiable safeguard this report already identified as
  mandatory.
- **Evidence**: `USAGE_DATA_FLOW.md` §3.4; Founder directive "ASES-B1-WU-A —
  Architecture Approval & Decision Recording" §3 FD-4.
- **Decision status**: **APPROVED (Option B — Project-Level Budget is the target
  architecture), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED and NOT ACTIVATED.** No
  `"project"` scope enum member, no `project_id` aggregation key, and no
  re-validation safeguard exist in code today. The current operative state
  remains identical to option (c) ("defer entirely") until the prerequisite below
  is satisfied — approval of the target does not itself activate the capability.
- **Conditions/prerequisites before implementation (all required, fail-closed)**:
  (1) an authoritative Work-Unit-to-Project mapping source must exist and be
  independently queryable (does not exist anywhere in this repository today);
  (2) every project-scoped aggregation/evaluation must re-validate
  `correlation.project_id` against that authoritative source at evaluation time,
  never trusting the usage record's self-reported value; (3) if the authoritative
  mapping cannot be verified for a given record, the system must fail closed
  (treat as `unavailable`/non-admitting), never fall back to the self-reported
  value or to `ALLOW`.
- **Documents reflecting this decision**: `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md`
  WU-G (updated, WU-A, to state Project-Level Budget is the approved target but
  remains BLOCKED pending the mapping source); `ARCHITECTURE_RISK_REGISTER.md` R-1
  (status updated, WU-A, to reflect APPROVED-target-but-not-implemented rather
  than "Open — FD-4 PENDING").
- **Future Work Units affected**: WU-D (correlation envelope, prerequisite for
  WU-G), WU-G (Project-Level Budget implementation — remains explicitly BLOCKED
  until the mapping-source prerequisite is independently satisfied and
  Founder-confirmed, not merely "the Founder picked Option B").

---

## FD-5 — Multiple Executions per Request

- **Current state**: One `execute()` call produces at most one `ases-usage/1`
  record; the aggregator dedups/conflicts purely by `request_id`
  (`USAGE_DATA_FLOW.md` §3.3, §4.1). No field or rule today represents "one
  request_id, several provider-internal executions."
- **Problem statement**: Should the identity/dedup semantics change to support
  multiple executions legitimately sharing one `request_id` (e.g. retries, or a
  provider that internally performs several calls per externally visible request)?
- **Available choices**:
  - (a) Keep current semantics: any two `complete` records under the same
    `request_id` with differing usage are `conflicted` and quarantined — a retry
    must always get a **new** `request_id`.
  - (b) Introduce a new, explicitly versioned dedup algorithm
    (`snapshot.py:5 ALGORITHM_VERSION` bump) that allows multiple linked executions
    under one request_id to be summed rather than quarantined, keyed by the
    proposed `correlation.execution_id`.
- **Technical consequences**: (b) directly changes `usage_signature` /
  `resolve_request`, which is a **Class 4 (breaking/semantic) change** per
  `USAGE_DATA_FLOW.md` §1.1 — it alters what "the same reported usage" means and
  would require re-interpretation of all historical evidence under the old
  algorithm version.
- **Governance consequences**: A silent semantic drift here is exactly what the
  mission forbids ("Không thay đổi semantics identity/dedup hiện hành nếu chưa có
  quyết định riêng và migration plan"). Any (b)-style change needs its own,
  separate Founder authorization plus a migration plan — not bundled into this
  design.
- **Backward compatibility**: (a) is fully backward compatible (status quo). (b) is
  **not** backward compatible without a versioned algorithm and explicit migration.
- **Risks**: Implementing (b) without a new `algorithm_version` would make
  historical dedup results silently reinterpretable — high risk, explicitly
  rejected for implementation in this report (see `MULTI_PROVIDER_ARCHITECTURE.md`
  §6 Option A, and `ARCHITECTURE_RISK_REGISTER.md` R-2).
- **Founder decision (WU-A, recorded verbatim)**: **Option A.**
  - Preserve current request identity semantics.
  - A retry must use a new `request_id`.
  - Conflicting complete usage records with the same `request_id` must remain
    quarantined.
  - Do not silently change deduplication semantics.
  - Do not weaken conflict detection.
- **Reasoning**: Matches this report's own prior recommendation (a) exactly — no
  change to `usage_signature`/`resolve_request`; option (b) (new versioned
  algorithm) remains explicitly rejected for this Work Unit.
- **Evidence**: `USAGE_DATA_FLOW.md` §3.3, §4.1; `aggregator.py:61-76`; Founder
  directive "ASES-B1-WU-A — Architecture Approval & Decision Recording" §3 FD-5.
- **Decision status**: **APPROVED (Option A — preserve current semantics),
  Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED (no change required)** — Option A
  is the status quo; `aggregator.py`'s existing dedup/conflict logic already
  satisfies this decision unmodified. No code change is needed or was made.
- **Conditions/prerequisites**: None — this decision requires no future
  implementation. It forecloses option (b) (Class 4 semantic change) unless a
  separate, dedicated Founder authorization with its own `algorithm_version` and
  migration plan is sought later — not assumed, not scheduled, by this decision.
- **Documents reflecting this decision**: No document required a content change
  beyond this register, since the architecture already reflected Option A as the
  only recommended path (`MULTI_PROVIDER_ARCHITECTURE.md` §6 Option A row;
  `ARCHITECTURE_RISK_REGISTER.md` R-2).
- **Future Work Units affected**: None scheduled; this decision is a standing
  constraint on all future Work Units (no Work Unit may introduce "many
  executions per request_id" dedup behavior without a separate Class-4
  authorization).

---

## FD-6 — Delayed Usage Re-Aggregation

- **Current state**: No automatic re-aggregation/re-evaluation trigger exists;
  late-arriving usage (e.g. async billing reconciliation) requires an operator to
  manually re-run `agg_cli.py`/`cli.py` (`USAGE_DATA_FLOW.md` §4.2).
- **Problem statement**: Should re-aggregation on delayed usage be manual,
  automatic (a scheduler/trigger component), or a hybrid (automatic detection,
  manual confirmation before the decision is revised)?
- **Available choices**:
  - (a) Manual only (status quo).
  - (b) Fully automatic: a scheduler/trigger re-runs aggregation/evaluation whenever
    new evidence for an already-evaluated scope appears.
  - (c) Hybrid: automatic detection/alerting that new evidence arrived for an
    already-decided scope, but re-evaluation stays an explicit, operator-confirmed
    action.
- **Technical consequences**: `aggregator.aggregate()` is already a pure function of
  its inputs (idempotent re-run), so (b)/(c) are technically straightforward to
  layer on top without changing the aggregation algorithm itself. The new
  complexity is entirely in "what triggers a re-run" and "what happens to an
  admission decision that already let a Work Unit proceed before the late usage
  changed the picture" — the mission's own boundaries mean ASES can re-evaluate and
  emit a new decision, but **enforcement of that revised decision is UO's
  responsibility, never ASES's**.
- **Governance consequences**: (b) introduces a standing automated component
  (operational complexity, a new thing to monitor/fail); (c) is lower-complexity and
  keeps a human in the loop for any decision reversal, which matches the
  Constitution's general preference for evidence-based, non-silent state changes.
- **Backward compatibility**: All three options are additive — none changes
  today's evaluator/aggregator contract.
- **Risks**: (b) risks silently re-opening an already-admitted Work Unit's budget
  status without anyone noticing; (a) risks real reconciliation drift going
  unnoticed indefinitely.
- **Founder decision (WU-A, recorded verbatim)**: **Option C.**
  - Automatically detect delayed, missing, invalid, duplicate, and conflicting
    usage evidence.
  - Support safe detection, retry of eligible read operations, normalization
    under approved rules, quarantine, logging, and alerting.
  - Technical states may be updated automatically.
  - Do **not** silently rewrite source evidence.
  - Do **not** silently reverse ALLOW/BLOCK decisions.
  - Operator confirmation is required before re-evaluation where the decision may
    affect enforcement.
  - Policy changes and production-impacting configuration changes require human
    approval.
  - General self-healing capabilities are outside FD-6 unless separately
    authorized.
- **Reasoning**: This expands this report's prior (c) ("hybrid: automatic
  detection/alerting, manual re-evaluation trigger") with explicit, narrower
  boundaries around what "automatic" may touch (detection/retry-of-reads/
  normalization-under-approved-rules/quarantine/logging/alerting and technical
  state only) versus what always needs a human (any re-evaluation affecting
  enforcement, any policy/production-config change, any general self-healing).
  No contradiction with the prior recommendation — the Founder's Option C is a
  stricter, more precisely bounded version of it.
- **Evidence**: `USAGE_DATA_FLOW.md` §4.2; Founder directive "ASES-B1-WU-A —
  Architecture Approval & Decision Recording" §3 FD-6.
- **Decision status**: **APPROVED (Option C — bounded automatic detection, manual
  enforcement-affecting re-evaluation), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED.** No automatic detection,
  scheduler, or alerting component exists today; re-aggregation remains fully
  manual (operator-run `agg_cli.py`/`cli.py`) until a future Work Unit implements
  the approved design.
- **Conditions/prerequisites before implementation**: (1) a precise, written
  definition of "safe retry of eligible read operations" and "normalization under
  approved rules" that cannot be read as licensing a rewrite of source evidence;
  (2) an explicit operator-confirmation gate in front of any re-evaluation that
  could change an existing ALLOW/WARN/BLOCK outcome; (3) the alerting/logging
  destination and content must not leak secrets or raw provider responses
  (consistent with G8).
- **Documents reflecting this decision**: `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md`
  — no new Work Unit added in WU-A (none was requested to be scheduled); a future
  "FD-6 re-aggregation trigger" Work Unit would need to be scoped against the
  bounded design above, not the simpler description previously in the roadmap.
- **Future Work Units affected**: Any future automatic re-aggregation/trigger
  Work Unit must be scoped exactly to this bounded design, not to a more general
  "self-healing" capability.

---

## FD-7 — Currency Convention

- **Current state**: `total_cost_usd` is the only cost field; its name implies USD
  but nothing in `validation.py` enforces or normalizes currency
  (`PROVIDER_ADAPTER_CONTRACT.md` §4; `USAGE_DATA_FLOW.md` §1).
- **Problem statement**: Should the platform keep a single implicit USD convention
  (every adapter must normalize to USD before populating `total_cost_usd`), or add
  an explicit currency field?
- **Available choices**:
  - (a) Keep `total_cost_usd` exactly as-is; document/enforce a platform-wide
    "always normalize to USD before populating this field" convention — zero
    schema change.
  - (b) Add a new, optional field (e.g. `cost_currency`, default/implied `"USD"`
    when absent) alongside the unchanged `total_cost_usd` — additive, Class 1.
  - (c) Rename/retype `total_cost_usd` into a currency-aware structure — **Class 3,
    breaking, explicitly excluded from this design's recommendations.**
- **Technical consequences**: (a) requires no code change but pushes the
  normalization burden onto every adapter author with no schema-level check that
  they did it correctly. (b) adds a verifiable signal (what currency this figure
  actually is) without touching the existing field's meaning.
- **Governance consequences**: The mission explicitly forbids silently changing the
  existing field's meaning ("Không được tự thay đổi ý nghĩa trường hiện có") — (c)
  is excluded on that basis alone.
- **Backward compatibility**: (a) and (b) are both fully backward compatible; (c)
  is not and is not proposed.
- **Risks**: Without either (a) enforced by convention or (b) made explicit, a
  future adapter could populate `total_cost_usd` with a non-USD figure
  undetected — a silent cost-governance error.
- **Founder decision (WU-A, recorded verbatim)**: **Option B.**
  - Add optional `cost_currency`.
  - Preserve `total_cost_usd` as normalized USD.
  - Never store EUR, VND, or another currency directly in `total_cost_usd`.
  - A currency field alone does not perform conversion.
  - Exchange-rate source, timestamp, and conversion convention must be defined
    before non-USD cost normalization is implemented.
- **Reasoning**: Matches this report's own prior recommendation (b) — an
  additive, optional `cost_currency` field alongside the unchanged
  `total_cost_usd` — while adding an explicit precondition this report had not
  yet spelled out: a currency *field* is not itself a currency *converter*, and
  normalizing a non-USD provider's cost into USD requires its own defined
  exchange-rate source/timestamp/convention before that normalization is trusted.
- **Evidence**: `USAGE_DATA_FLOW.md` §1; Founder directive "ASES-B1-WU-A —
  Architecture Approval & Decision Recording" §3 FD-7.
- **Decision status**: **APPROVED (Option B — add optional `cost_currency`,
  `total_cost_usd` stays normalized-USD-only), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED.** No `cost_currency` field exists
  in `usage.json` today; no exchange-rate source/timestamp/convention is defined
  anywhere in this repository.
- **Conditions/prerequisites before implementation**: (1) add `cost_currency` as
  optional, additive (Class 1, `additionalProperties: true` already permits it
  without a schema version bump); (2) every adapter populating `total_cost_usd`
  must normalize to USD **before** writing it — `cost_currency` records what the
  underlying currency was, it does not perform the conversion; (3) if any adapter
  ever needs to report a non-USD-normalized cost, the exchange-rate source,
  timestamp of the rate used, and the rounding/conversion convention must be
  defined and Founder-reviewed first — not implied by simply adding the field.
- **Documents reflecting this decision**: `USAGE_DATA_FLOW.md` §1.1 (row updated,
  WU-A, to cite Option B instead of a bare recommendation).
- **Future Work Units affected**: Any adapter Work Unit (including WU-E) that
  populates `total_cost_usd` for a non-USD-billed provider must honor this
  convention; no exchange-rate/conversion component is scheduled or authorized
  by this decision.

---

## FD-8 — First Second Provider

- **Current state**: Zero real second adapters exist. The capability matrix in the
  prior investigation (`MULTI_PROVIDER_ARCHITECTURE.md` §0 provenance;
  cross-cited here) lists DeepSeek and OpenAI field mappings as
  **ASSUMPTION/EXTERNAL** — taken from public API documentation, never inspected
  against a real raw response captured in this repository.
- **Problem statement**: Which provider should receive the first real second
  adapter implementation?
- **Available choices and evaluation** (per mission §6.W6 criteria):

| Criterion | DeepSeek | OpenAI |
|---|---|---|
| Raw usage response | Publicly documented `prompt_tokens`/`completion_tokens`; cache fields documented as `prompt_cache_hit_tokens`/`prompt_cache_miss_tokens` — **neither captured in this repo** | Publicly documented `prompt_tokens`/`completion_tokens`/`total_tokens`; cache as `prompt_tokens_details.cached_tokens` — **neither captured in this repo** |
| Official API documentation | OpenAI-compatible chat/completions shape — low adapter-complexity delta from the existing contract shape | Also OpenAI-compatible (it is the reference shape); same low delta |
| Cached/reasoning token reporting | Reasoner-model reasoning tokens not publicly documented in a verifiable form | `completion_tokens_details.reasoning_tokens` is documented for reasoning models |
| Cost reporting | Typically computed from token counts × published per-model price, not returned as a single field | Same pattern |
| Streaming/retry behavior | Unverified — no adapter exists | Unverified — no adapter exists |
| Usage completeness | Unverified | Unverified |
| Adapter implementation complexity | Low (OpenAI-compatible shape, close to existing Claude CLI contract's parsing pattern) | Low, for the same reason |
| Testability | Equal — both require real captured responses before any adapter can be trusted | Equal |
| Operational value | Named explicitly by the Founder's model-assignment context as a provider already integrated into this Hermes session's own routing (`provider=deepseek` appears in this session's own router logs, §0) — i.e. there is already an operational credential/path to DeepSeek in this environment | No equivalent operational signal observed in this session |

- **Founder decision (WU-A, recorded verbatim)**: **DeepSeek.**
  - This is a provider-selection decision, not implementation authorization.
  - No paid API expenditure is authorized by FD-8.
  - Before adapter implementation, actual raw DeepSeek API responses must be
    inspected.
  - Verify prompt tokens, completion tokens, cache usage, reasoning usage,
    streaming, retry behavior, and usage completeness.
  - Do not claim technical compatibility until evidence exists.
- **Evidence**: Founder directive "ASES-B1-WU-A — Architecture Approval &
  Decision Recording" §3 FD-8.
- **Decision status**: **APPROVED (DeepSeek), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT IMPLEMENTED.** No DeepSeek adapter exists in
  this repository; confirmed by directory listing this session —
  `enforcement/adapters/` contains only `agent_provider_contract/`,
  `ases-agent/` (unrelated Phase 1 auth adapter), `claude-cli/`, `hermes/`
  (the Hermes enforcement hook, unrelated to provider adapters), and
  `token_efficiency/`. No `deepseek-api/`, `deepseek/`, or similarly named
  directory exists.

### FD-8 addendum — Existing DeepSeek Provider Reuse (Founder mid-session
steering, recorded verbatim and investigated in WU-A)

> "The ecosystem already has an existing DeepSeek provider integration in
> Hermes. Do NOT install, recreate, or duplicate the DeepSeek provider. WU-A
> must document and distinguish: (1) Existing DeepSeek provider integration in
> Hermes. (2) ASES-specific DeepSeek ProviderAdapter, which is a separate
> integration responsibility. (3) The existing provider's actual capabilities
> versus the usage fields ASES requires. Inspect and verify the existing Hermes
> DeepSeek provider implementation and available usage evidence before making
> any compatibility claims. Reuse the existing provider integration where
> architecturally appropriate. Do not assume that Hermes provider availability
> automatically means ASES usage normalization is complete. Do not modify Hermes
> provider implementation or build the ASES adapter under WU-A. Record the exact
> evidence, remaining integration gaps, and prerequisites for a future WU-E
> implementation. No duplicate provider installation, no unnecessary credential
> configuration, and no paid API calls."

**Investigation performed in WU-A (read-only; no Hermes file modified, no API
call made):**

| # | Item | Finding (FACT, inspected this session) |
|---|---|---|
| 1 | Existing DeepSeek provider integration in Hermes | `~/.hermes/hermes-agent/plugins/model-providers/deepseek/__init__.py` (64 lines) + `plugin.yaml` (`name: deepseek-provider`, `kind: model-provider`). Registers a `DeepSeekProfile(ProviderProfile)` via `providers.register_provider`, with `env_vars=("DEEPSEEK_API_KEY",)`, `base_url="https://api.deepseek.com/v1"`, aliases `("deepseek-chat", "deep-seek")`, `fallback_models=("deepseek-v4-pro", "deepseek-flash")`. Its only logic (`build_api_kwargs_extras`) shapes **outgoing** request parameters (`thinking`/`reasoning_effort` toggles for V4+ models) — it does not parse or expose any response `usage` object. This is a Hermes-platform LLM-routing component, in Hermes's own codebase (`~/.hermes/hermes-agent/`), configured in `~/.hermes/config.yaml:2232-2234` (`fallback_providers: provider: deepseek, model: deepseek-flash, base_url: https://api.deepseek.com/v1`). It is entirely separate from, and has zero code overlap with, the ASES-DeepSeek repository at `/mnt/d/AI/ASES-DeepSeek`. |
| 2 | ASES-specific DeepSeek `ProviderAdapter` | **Does not exist.** It would be a new module under `enforcement/adapters/deepseek-api/` inside the ASES-DeepSeek repository (per `PROVIDER_ADAPTER_CONTRACT.md` §2, §11; `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` WU-E), implementing `normalize_usage()` to turn a raw DeepSeek response into `ases-usage/1`. This is a **separate integration responsibility** from item 1 — different repository, different schema, different consumer (ASES's budget/aggregation pipeline, not Hermes's chat loop). |
| 3 | Existing provider's actual capabilities vs. ASES's required fields | The Hermes plugin (item 1) itself exposes **no** per-call token usage. Real DeepSeek token telemetry **does** already flow through Hermes at the router/logging layer — observed directly this session in `~/.hermes/logs/agent.log`, e.g. `API call #13: model=deepseek-flash provider=deepseek in=175263 out=285 total=175548 latency=1.8s cache=172288/175263 (98%)`. This gives input-token-like, output-token-like, and cache-read-like figures per call, keyed by Hermes session id + call number — **not** by ASES's `request_id`/`work_unit_id`. It carries **no cost field**, **no reasoning/thinking-token breakdown**, and **no schema validation** (it is a log line, not a structured, consumable object). |
- **Explicit conclusion (per the Founder's instruction not to over-claim)**: Hermes
  already having a working, credentialed DeepSeek connection — and Hermes's own
  router already observably capturing DeepSeek input/output/cache token counts —
  is real, positive evidence for FD-8's "operational proximity" factor. It is
  **not** evidence that ASES usage normalization is anywhere near complete: no
  code anywhere maps DeepSeek's raw response (or Hermes's log line) onto
  `ases-usage/1`; no cost figure is available from either source; no
  correlation to an ASES `request_id`/`work_unit_id` exists. "Hermes provider
  availability" and "ASES usage normalization is complete" are explicitly **not**
  the same fact, and this document does not conflate them.
- **Reuse guidance (architectural, not implemented in WU-A)**: a future WU-E
  DeepSeek `ProviderAdapter` should reuse the **same credential and connectivity
  convention** Hermes already uses (`DEEPSEEK_API_KEY` env var, `https://api.deepseek.com/v1`
  base URL) rather than provisioning a second, duplicate credential path — this
  is a reuse-of-convention recommendation, not a code dependency; the ASES
  adapter and the Hermes plugin remain two separate pieces of code in two
  separate repositories, each owned by its own system.
- **No action taken in WU-A**: no Hermes file was modified; no ASES adapter was
  built; no API call (paid or otherwise) was made. The `agent.log` lines cited
  above are from calls that already happened during this session's own
  unrelated operation, not a call made to produce this evidence.
- **Remaining integration gaps before WU-E can start (updates
  `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` WU-E, recorded here)**:
  (1) no raw DeepSeek chat-completion response has been captured/inspected in
  this repository — `prompt_tokens`/`completion_tokens`/cache/reasoning field
  names remain ASSUMPTION/EXTERNAL (per `ARCHITECTURE_RISK_REGISTER.md` A-1);
  (2) no cost-field behavior is known (does DeepSeek return a cost figure, or
  only token counts needing a separate price-table multiplication?); (3) no
  streaming/retry behavior is known; (4) no decision has been made on whether
  the future ASES adapter calls the DeepSeek API directly (its own HTTP client,
  mirroring `claude_adapter.py`'s subprocess-invocation pattern but for an HTTP
  API instead) or whether it could, architecturally, observe usage through
  Hermes's existing routing layer instead — **this fourth item is a design
  question for WU-E, not decided or recommended one way or the other by this
  WU-A record**, since it was not investigated by the Founder's steering
  instruction with a preference either way, and both are plausible depending on
  how/where an ASES adapter's `execute()` call would actually be invoked.

---

## FD-9 — B1 Implementation Authorization

- **Current state**: This mission is an **Architecture Design Mission**. No
  implementation Work Unit has been opened or authorized by it.
- **Problem statement**: Does completing this architecture design package itself
  authorize starting B1 implementation?
- **Founder decision (WU-A, recorded verbatim)**: **WU-A ONLY.**
  > "Ưu tiên WU-A trước. Sau khi hoàn tất và kiểm tra governance, báo cáo Founder
  > để quyết định Work Unit tiếp theo."
  - WU-A is authorized.
  - WU-B through WU-H remain unauthorized.
  - Completion of WU-A does not automatically authorize the next Work Unit.
  - Stop after WU-A and report to Founder.
- **Reasoning**: Confirms, in the Founder's own words, exactly the answer this
  register already recorded before WU-A began ("No" — architecture approval ≠
  implementation authorization) — now scoped specifically to authorize WU-A's own
  execution (decision recording) while all implementation Work Units stay closed.
- **Evidence**: Founder directive "ASES-B1-WU-A — Architecture Approval &
  Decision Recording" §1 Founder Authorization, §3 FD-9, §9 Final Instruction.
- **Decision status**: **APPROVED (WU-A ONLY), Founder, WU-A, 2026-12-15.**
- **Implementation status**: **NOT APPLICABLE to WU-A itself** (WU-A is a
  decision-recording Work Unit, not a code-implementation one — its own
  "implementation" is this document update). **WU-B through WU-H remain NOT
  AUTHORIZED** and must not be started, scheduled as active, or implied as
  approved by WU-A's completion.
- **Conditions/prerequisites**: Each of WU-B through WU-H requires its own,
  separate, explicit Founder authorization naming that specific Work Unit —
  WU-A's completion report (`MILESTONE_COMPLETION_REPORT.md`, WU-A section) ends
  with a recommended-next-Work-Unit suggestion, which is a recommendation only,
  not a self-authorization.

### FD-9 update (WU-B governance remediation, 2026-12-15)

Consistent with the rule above, the Founder subsequently gave a **separate,
explicit** authorization naming WU-B specifically: "FOUNDER AUTHORIZATION —
ASES-B1 WU-B GOVERNANCE REMEDIATION & PROVIDERADAPTER IMPLEMENTATION" §1,
"Founder approves completion of the narrowly scoped governance remediation
required to unblock ASES-B1-WU-B — ProviderAdapter Protocol," explicitly
scoped to WU-B only ("This authorization does NOT authorize WU-C, WU-D, WU-E,
WU-F, WU-G, or WU-H"). This does not change FD-9's original decision text
above; it records that the next, separate authorization FD-9 anticipated has
now occurred, narrowly, for WU-B — WU-C through WU-H remain exactly as
unauthorized as FD-9 originally stated.

### FD-9 update (WU-C authorization, 2026-12-15)

A separate, explicit authorization was subsequently given naming WU-C
specifically: "ASES-B1 — WU-B Closure & WU-C Execution Authorization" §1,
"The Founder explicitly authorizes the next Work Unit: WU-C — Evidence
Concurrency Hardening. This authorization applies to WU-C only." The same
directive (§2) instructed: "If the canonical governance mechanism does not
validly authorize WU-C paths, stop and prepare a narrow Change Request. Do not
bypass enforcement or modify unrelated task fields." Unlike the WU-B
remediation authorization, this directive did not explicitly grant the Agent
authority to *apply* a `CURRENT_TASK.md` amendment — only to prepare one. The
Agent accordingly prepared `CHANGE_REQUEST-WU-C-SCOPE.md` and did **not** edit
`CURRENT_TASK.md`; WU-C implementation remains BLOCKED pending that CR's §8
decision. WU-D through WU-H remain exactly as unauthorized as FD-9 originally
stated.

### FD-9 update (WU-D authorization, 2026-12-15)

A separate, explicit authorization was subsequently given naming WU-D
specifically: "ASES-B1 — WU-D Correlation Envelope" §1, "The Founder
explicitly authorizes implementation of: WU-D — Correlation Envelope. This
authorization is limited to WU-D. WU-E through WU-H remain unauthorized." The
same directive also recorded WU-B as FOUNDER ACCEPTED/CLOSED and WU-C as
FOUNDER ACCEPTED WITH CONDITIONS/CLOSED. Per §2 of the WU-D directive ("STOP
and await separate Founder approval to apply the amendment"), the Agent
prepared `CHANGE_REQUEST-WU-D-SCOPE.md` and did **not** edit
`CURRENT_TASK.md`; WU-D implementation remains BLOCKED pending that CR's §10
decision. WU-E through WU-H remain exactly as unauthorized as FD-9 originally
stated.

### FD-9 update (WU-D Founder acceptance, 2026-12-15)

Subsequent to the above, `CHANGE_REQUEST-WU-D-SCOPE.md` §10 was Approved by
the Founder, the amendment was applied to `CURRENT_TASK.md`, and WU-D was
implemented and independently re-verified read-only (11 new regression tests,
0 pre-existing tests modified, full suite 391 ran/390 passed/1 skipped/0
failed). The Founder then issued a separate, explicit directive, "TASK:
RECORD FOUNDER ACCEPTANCE — WU-D" (this session, 2026-12-15): "Founder has
explicitly confirmed: WU-D = FOUNDER ACCEPTED / CLOSED." **WU-D status is now
FOUNDER ACCEPTED / CLOSED**, mirroring WU-B and WU-C. This does not retroactively
alter the historical note immediately above (which accurately describes the
state at the time it was written); it records the subsequent, later decision.
WU-E through WU-H remain exactly as unauthorized as FD-9 originally stated.

---

## Cross-decision dependency notes

- FD-3 (registry ownership — **APPROVED: Hybrid**) requires the actual
  dispatch-owner to be verified, with no assumption of UO, before any registry
  Work Unit is scheduled — implementing one in the wrong place would need to be
  relocated.
- FD-4 (project budget — **APPROVED as target, Option B**) depends on the
  correlation envelope **and** an authoritative project-assignment source that
  does not yet exist anywhere in this repository — approval of the target does
  not activate the capability; the re-validation safeguard is a hard
  prerequisite, not an alternative.
- FD-5's option (b) and FD-7's option (c) (rename) remain explicitly rejected —
  FD-5 Option A and FD-7 Option B are now the Founder's recorded decisions, and
  both already matched this report's own prior recommendation, so no conflict
  exists. These specific rejected sub-options should not be revived without a
  dedicated, Class-4-labeled (FD-5) or Class-3-labeled (FD-7) Work Unit of their
  own.
- FD-8 (**APPROVED: DeepSeek**, provider-selection only) and FD-9
  (**APPROVED: WU-A ONLY**) remain independent: choosing a provider does not
  itself authorize building its adapter (WU-E); FD-9 is the separate gate for
  that, and FD-9 explicitly keeps WU-E (and every other implementation Work
  Unit) unauthorized as of this record.
- FD-6 (**APPROVED, bounded Option C**) and FD-4 interact: if FD-4's prerequisite
  is later satisfied and project-level budget is activated, FD-6's bounded
  automatic-detection design must also cover project-scoped decisions, not only
  work-unit-scoped ones — this is flagged for the Founder's awareness, not
  resolved here.
- **No FD among FD-3 through FD-9 remains PENDING as of this WU-A update.** All
  seven carry an explicit Founder-approved choice, separated from a
  not-implemented status and named implementation prerequisites. FD-1 and FD-2
  (continuity note, top of this file) remain outside this register's
  substantive scope, unchanged.

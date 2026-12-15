# ARCHITECTURE RISK REGISTER — ASES-B1-WU01

## 1. Risk Table

| ID | Risk | Likelihood | Impact | Disposition | Mitigation | Status |
|---|---|---|---|---|---|---|
| R-1 | Project-scoped budget trusts self-reported `correlation.project_id` without re-validation, enabling spend misattribution or budget-ceiling evasion | Medium (if the mapping-source prerequisite is skipped) | High (governance-integrity) | **Reject** implementation without re-validation | Mandatory re-derivation against an authoritative project record before any project-scoped `ALLOW`/`BLOCK` (FD-4 WU-G) | Open — FD-4 **APPROVED as target (Option B), NOT ACTIVATED**; risk persists until the mapping-source + re-validation prerequisite is independently built, not resolved by Founder approval alone |
| R-2 | "Many executions per request_id" dedup-semantics change implemented without a new `algorithm_version`, silently reinterpreting historical evidence | Low (rejected option) | High (Class 4 breaking) | **Reject** unless versioned | New `algorithm_version` + explicit migration + Founder authorization required (FD-5) | Closed as a near-term risk — FD-5 **APPROVED: Option A (preserve current semantics)**; option (b) remains foreclosed absent a dedicated future Class-4 authorization |
| R-3 | Evidence persistence TOCTOU race under concurrent writers (two adapters writing near-simultaneously) corrupts or loses a usage/decision record | Medium (rises with every additional concurrent adapter) | Medium (data loss/corruption, not unauthorized access) | **Quarantine/Retry** via hardening | File lock + atomic rename (WU-C, Option A+B) | Open — not yet implemented |
| R-4 | Cross-provider `request_id` collision produces a `conflicted` quarantine whose `differing_fields` diagnostic is empty (only `provider_id` differs, which `differing_fields()` does not inspect) | Low (requires an actual id collision across providers) | Low (diagnosability only — the record is still correctly quarantined, never wrongly admitted) | **Alert** (improve diagnostic) | Extend `differing_fields()`'s reported fields to include `provider_id`/`work_unit_id` mismatches explicitly, or document the limitation | Open — newly identified this session (`MULTI_PROVIDER_ARCHITECTURE.md` §2, finding #11), not in the prior investigation |
| R-5 | A new provider's raw response format changes without notice (API versioning) | Medium (external dependency) | Medium | **Reject/Quarantine** stale mapping | `validate_usage` already coerces unknown/malformed values to `null` rather than fabricating; adapter authors must monitor provider changelogs | Open — process discipline, not a code gap |
| R-6 | Provider returns negative token/cost values | Low | Medium (would corrupt budget totals if accepted) | **Reject** | Already enforced: `_is_nonneg_int`/`_is_nonneg_number` reject negatives (`validation.py:176-181`) | **Closed** — already implemented and tested |
| R-7 | Provider cost unavailable (no cost field returned) | Medium (not all providers return cost) | Low | **Accept as partial/unavailable** | Schema already supports `total_cost_usd = null`; evaluator already treats missing `total_cost_usd` as `UNAVAILABLE` for a cost-metric policy, never `ALLOW` | **Closed** — already implemented and tested |
| R-8 | Currency mismatch (a provider's cost is not actually USD, but is written into `total_cost_usd` uncritically) | Medium (rises the moment a non-USD-billed provider is added) | Medium (silent cost governance error) | **Reject/Alert** | FD-7 — explicit currency convention (enforced USD-normalization or explicit currency field) | Open — FD-7 **APPROVED: Option B (add optional `cost_currency`; `total_cost_usd` stays normalized-USD-only)**, NOT IMPLEMENTED; exchange-rate source/timestamp/convention still undefined |
| R-9 | Unknown provider_id reaches ingestion with no registered adapter/registry entry | Medium (once a registry exists) | Low-Medium | **Reject at ingestion** | Registry (ownership TBD, FD-3) should reject dispatch to an unregistered provider_id before any execution is attempted; schema itself permits any string (by design, extensibility) | Open — FD-3 **APPROVED: Option C (Hybrid)**, dispatch-owner verification and registry implementation both still pending |
| R-10 | Adapter version mismatch (a new adapter version changes its own output shape without the consumer noticing) | Low | Low-Medium | **Alert** | `adapter_version` field already exists (`ases-provider/1`); no automated compatibility check consumes it today — a future Work Unit could add one, not proposed here | Open — no current mitigation beyond the existing version field being informational |
| R-11 | Delayed/async usage arrives after a Work Unit's budget decision already admitted it, with no automatic re-evaluation | Medium (becomes real the moment any provider reports cost asynchronously/with reconciliation delay) | Medium (stale decision persists) | **Defer** (operator-driven today) | FD-6 — automatic detection/alert at minimum; full automation not recommended without further operational-complexity analysis | Open — FD-6 **APPROVED: bounded Option C** (automatic detection/retry-of-reads/normalization/quarantine/logging/alerting; manual confirmation required before any enforcement-affecting re-evaluation), NOT IMPLEMENTED |
| R-12 | Corrupted evidence file (bit rot, partial write, manual tampering) is loaded and trusted | Low | Medium | **Reject** | Already enforced: SHA-256 sidecar verified on every `load_json`, raises on mismatch (`evidence.py:61-76`) | **Closed** — already implemented and tested; disclosed as integrity-only, not authenticity |
| R-13 | A privileged actor with filesystem access to `~/.ases/evidence` rewrites both a record and its sidecar consistently | Low (requires local privileged access) | High if it occurs | **Accept as disclosed limitation** | Out of scope for a hash-only integrity mechanism; would require a signing/authenticity scheme, not proposed in this design (no evidenced need at current scale) | Open — accepted, disclosed, not mitigated in this design |
| R-14 | A second provider's adapter fabricates a usage value instead of returning null when unsupported | Medium (depends entirely on the new adapter author's discipline) | High (false budget data) | **Reject** via code review + test requirement | WU-E acceptance criteria mandate the same coerce-or-null discipline as the Claude adapter, tested adversarially | Open — process + test gate, not yet built |
| R-15 | ASES's adapter/registry work creeps into performing admission or dispatch, breaching the mission's System Boundaries | Medium (an ASES-owned registry, FD-3 option (a), is the likely vector) | High (governance boundary violation) | **Reject** | FD-3 recommendation (b)/(c): registry ownership stays outside ASES, or ASES ships only the interface+adapters, never a dispatcher | Open — FD-3 **APPROVED: Option C (Hybrid)**: dispatch-owner verification required before any registry implementation; Founder explicitly instructed not to assume UO ownership without architectural evidence, directly mitigating this risk's likely vector |
| R-16 | Secrets/credentials for a new provider leak into logs, evidence, or committed config | Low (if discipline is followed) | High if it occurs | **Reject/Alert** | Existing adapters store no credentials (`claude-cli/README.md:28`: "No credentials are stored"); same rule must apply to any new adapter's `config.json` | Open — process discipline for future adapters |

## 2. Failure Handling Flow (W8 / mission §8)

```mermaid
flowchart TD
    IN["Incoming raw provider output"] --> PARSE{"Parseable JSON?"}
    PARSE -- No --> UNAVAIL["completeness = unavailable\nsource = unavailable\n(never fabricate)"]
    PARSE -- Yes --> FIELDS{"Core fields present?"}
    FIELDS -- "0 of 4" --> UNAVAIL
    FIELDS -- "1-3 of 4" --> PARTIAL["completeness = partial"]
    FIELDS -- "4 of 4" --> NEGCHK{"Any negative value?"}
    NEGCHK -- Yes --> REJECT["validate_usage REJECTS\n(ValidationError) -> never persisted as valid"]
    NEGCHK -- No --> COMPLETE["completeness = complete\nsource = provider-reported"]

    PARTIAL --> AGGREGATE["Aggregator: partial/unavailable totals\n(never drives ALLOW)"]
    UNAVAIL --> AGGREGATE
    COMPLETE --> DEDUP{"Another complete record,\nsame request_id?"}
    DEDUP -- "No / identical" --> AGGREGATE2["Aggregator: complete totals"]
    DEDUP -- "Differs" --> CONFLICT["Quarantined: conflicts[]\ncompleteness_status = conflicted\n-> M3 input = partial (never complete)"]

    AGGREGATE --> EVAL1["Evaluator: UNAVAILABLE\n(never ALLOW)"]
    CONFLICT --> EVAL1
    AGGREGATE2 --> EVAL2{"measured >= block_threshold?"}
    EVAL2 -- Yes --> BLOCK["BLOCK — admits_next=false"]
    EVAL2 -- No --> EVAL3{"measured >= warning_threshold?"}
    EVAL3 -- Yes --> WARN["WARN — admits_next=true, recorded"]
    EVAL3 -- No --> ALLOW["ALLOW — admits_next=true"]
```

## 3. Failure-Scenario Disposition Table (mission §8 exhaustive list)

| Scenario | Behavior | Evidence |
|---|---|---|
| Provider returns usage missing some fields | **Accept as partial** | `validate_usage` completeness rules (`validation.py:218-226`) |
| Provider changes response format (new/renamed fields) | **Reject the unrecognized shape** (adapter's own parsing fails to find the expected keys → fields become `null` → `partial`/`unavailable`, never guessed) | `claude_adapter.py:150-162` coerce-or-null pattern |
| Model alias changes | **Accept, but log as informational** — no `model_id` field exists today to even detect this (NEW-1 gap, not modeled); not a validation failure today | `PROVIDER_ADAPTER_CONTRACT.md` §4 |
| Usage returned slowly (delayed) | **Defer** — re-aggregation is operator-driven (FD-6) | `USAGE_DATA_FLOW.md` §4.2 |
| API timeout | **Accept partial usage already captured before the timeout; mark execution TIMED_OUT independently** | `claude_adapter.py:236-251` |
| Retry | **Accept as a new, independent record under a new request_id** — never reuse the old request_id | `USAGE_DATA_FLOW.md` §4.1 (existing rule) |
| Duplicate response (same request_id, identical content) | **Accept/dedup silently to one record** | `aggregator.py:71-76` |
| Duplicate response (same request_id, differing content) | **Quarantine** (conflicts[]) | `aggregator.py:71-76` |
| Invalid token counts (negative, non-integer) | **Reject** | `validation.py:176-181` |
| Negative cost | **Reject** | `validation.py:180-181` (`_is_nonneg_number`) |
| Currency mismatch | **Alert** (FD-7 **APPROVED: Option B** — `cost_currency` approved but not yet implemented; enforcement does not yet exist) | R-8 |
| Provider cost unavailable | **Accept as null/unavailable; never drives a cost-metric ALLOW** | `evaluator.py:97-102` |
| Concurrent aggregation (two aggregator runs overlapping) | **Accept — `aggregate()` is a pure function; re-running produces a consistent result from whatever evidence exists at read time**; the underlying evidence *write* race is R-3, not an aggregation-read race | `aggregator.py:90-97` |
| Corrupted evidence | **Reject** (hash mismatch raises) | `evidence.py:61-76` |
| Adapter version mismatch | **Alert** (informational field only, no enforcement) | R-10 |
| Unknown provider | **Accept at schema level (free string); reject at registry/dispatch level once a registry exists** | R-9, FD-3 |

No scenario above allows invalid/incomplete data to reach the budget evaluator as
"reliable" — the `completeness != complete` → `UNAVAILABLE` chain (never a false
`ALLOW`) is preserved in every row.

## 4. Unresolved Assumptions Inventory

| # | Assumption | Status | Why it matters |
|---|---|---|---|
| A-1 | DeepSeek's `prompt_cache_hit_tokens`/`prompt_cache_miss_tokens` map cleanly onto `cache_creation_input_tokens`/`cache_read_input_tokens` | ASSUMPTION/EXTERNAL, **still UNVERIFIED after WU-A's investigation** — WU-A inspected Hermes's existing DeepSeek provider plugin (`~/.hermes/hermes-agent/plugins/model-providers/deepseek/__init__.py`) and confirmed it shapes only outgoing request parameters, never parses a response `usage` object, so it provided no evidence toward or against this mapping (`FOUNDER_DECISION_REGISTER.md` FD-8 addendum) | Would need an explicit field-mapping decision per adapter (WU-E), not assumed equivalent |
| A-1b (new, WU-A) | Hermes's own router/log layer (`~/.hermes/logs/agent.log`) already captures DeepSeek per-call `in=`/`out=`/`cache=X/Y` figures | **FACT, observed this session** (e.g. `API call #13: model=deepseek-flash provider=deepseek in=175263 out=285 total=175548 cache=172288/175263 (98%)`) — but keyed by Hermes session+call-number, not ASES `request_id`/`work_unit_id`; carries no cost or reasoning-token breakdown | Lowers (does not resolve) FD-8's "usage completeness" unknown; does **not** substitute for a real `normalize_usage()` mapping built against DeepSeek's actual raw API response (not Hermes's log line) |
| A-2 | OpenAI's `completion_tokens_details.reasoning_tokens` maps onto `thinking_tokens` | ASSUMPTION/EXTERNAL, UNVERIFIED | Same — mapping decision, not an assumed equivalence |
| A-3 | DeepSeek/OpenAI compute cost server-side and return it in a single field, as Claude CLI's `total_cost_usd` does | ASSUMPTION/EXTERNAL, UNVERIFIED | If false, cost must be computed client-side from a pricing table — a different, bigger design (flagged under §12 "pre-execution cost simulation" dependency) |
| A-4 | Harness² exposes any token/cost usage at all | **NOT INVESTIGATED** | No adapter design should be attempted for Harness² before this is confirmed from its actual source (mission §2 item 1) |
| A-5 | DSH exposes a per-request/per-work-unit usage breakdown (vs. only session-cumulative) | **NOT INVESTIGATED** — the existing `ASES_DSH_INTEGRATION_REPORT.md` describes only the Task-Gate/scope lifecycle, never token usage | If DSH only has session-cumulative figures, the correct design is `completeness=unavailable` at work-unit scope, never an even/guessed split |
| A-6 | Universal-Orchestrator's admission path currently consumes `ases-budget-decision/1` | DOC-CLAIM only (`ases-uo-governance-integration/FINAL_AUDIT_REPORT.md` describes Task-Gate/scope admission, not budget) — **not re-verified this session** (UO repository not opened; mission's named `Repository` field is ASES-DeepSeek only) | If false, the budget decision this pipeline produces has no real consumer today outside this repository's own tests |
| A-7 | A "B1 Readiness Report" referenced by `token-efficiency-m1-m5-acceptance/APPROVED_DECISIONS.md` exists | **Searched for and not found** anywhere on this machine or in this repository | Flagged as a missing-document discrepancy, not fabricated here (`MULTI_PROVIDER_ARCHITECTURE.md` §0) |

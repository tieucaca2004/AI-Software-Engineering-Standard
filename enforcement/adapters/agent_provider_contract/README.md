# ASES Agent Provider Contract

Provider-neutral integration contract between ASES Core and Agent Provider adapters.
This contract standardizes the adapter↔provider handoff only. It does **not** own
governance, authorization, orchestration, or policy. ASES Core remains the sole
authority for authorization, scope, and the final Work Unit result.

## Schemas

| Schema | Purpose |
|---|---|
| `ases-provider/1` | Provider identity + capability declaration |
| `ases-exec-request/1` | Execution request carrying Work Unit identity, authorization references, objective, scope, and provider config |
| `ases-exec-result/1` | Normalized execution result with independent execution / output / evidence outcomes |
| `ases-usage/1` | Token usage record (normalized provider-reported usage) |

## Key invariants

- **Three independent axes:** `status` (execution), `output_state` (output collection),
  `evidence_state` (evidence collection). Collection failure never relabels execution status.
- **Termination semantics:** `completed_utc` = natural completion; `terminated_utc` =
  observed termination (never implies the adapter initiated it); `termination_reason` ∈
  `none|start-failed|timeout|interrupted|external|lost-observability`; `termination_mechanism`
  is the kill method (required for adapter-initiated, optional for external, null otherwise).
- **UNKNOWN** (`lost-observability`) is never classified `INTERRUPTED` without termination
  evidence, never auto-retried, and never reports `evidence_state=complete`.
- **Fail-closed forward compatibility:** unknown execution-config fields are rejected
  (they may be constraining/security); unknown provider-identity fields are informational
  and ignored.
- **Authorization traceability:** the adapter verifies reference consistency; it does
  **not** grant authorization and does **not** prove authorization authenticity
  (established only by trusted invocation + post-execution ASES delta/scope).

## Validation

`validation.py` provides `validate_provider`, `validate_request`, `validate_result`,
and `validate_usage` (stdlib-only, deterministic). See `tests/test_contract.py` and
`tests/test_usage.py`.

## `ases-usage/1` semantics

- **Required core metrics:** `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`.
- **Optional metrics:** `thinking_tokens`, `total_cost_usd` (nullable without invalidating a complete record).
- **Completeness:** `complete` = all four core metrics non-null; `partial` = at least one (not all) core metric non-null; `unavailable` = all four core metrics null and `source=unavailable`.
- **Zero vs null:** `0` is a reported value; `null` means not reported.
- **Terminology:** use `complete provider-reported usage`, never `verified usage` (no independent verification exists).
- **Optional `correlation` object (ASES-B1-WU-D, additive):** a record may carry
  an optional `correlation` object with any of `project_id`, `orchestration_id`,
  `execution_id`, `session_id` — identifiers letting a human/analytics system
  group records across systems, without affecting what the pipeline computes.
  No schema change was needed: `schemas/usage.json` already declares
  `"additionalProperties": true`, and `validate_usage` has no reject-unknown-key
  check, so `correlation` was already structurally permitted before this
  documentation existed.

  `correlation` is carried but **never interpreted** by `validate_usage`,
  `aggregator.usage_signature`, `aggregator.resolve_request`, or
  `evaluator.evaluate`:
  - `usage_signature` builds its identity/dedup tuple from named fields
    (`request_id`, `work_unit_id`, `provider_id` + the 4 core + 2 optional
    metrics) only — `correlation` is never read.
  - `resolve_request` compares records solely via `usage_signature()`.
  - `evaluate` never receives a raw usage record at all; it only sees the
    aggregate's prepared `total_tokens`/`total_cost_usd`/`completeness` input,
    which never carries `correlation`.
  - A record with `correlation` absent behaves byte-identically to a record
    that never had this documentation.

  **Do not treat `correlation.project_id` as authoritative project
  membership.** It is self-reported, optional metadata; any future
  project-scoped budget aggregation (FD-4, not activated) must independently
  re-derive/validate project membership against an authoritative record
  before using it for any `ALLOW`/`BLOCK` decision — never trust a
  self-reported correlation value for budget scoping. No adapter in this
  repository is required to populate `correlation`; population remains
  optional and adapter-chosen.

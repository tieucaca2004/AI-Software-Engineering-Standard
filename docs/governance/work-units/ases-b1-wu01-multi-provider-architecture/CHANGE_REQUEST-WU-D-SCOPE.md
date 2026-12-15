# CHANGE REQUEST — ASES-B1-WU-D SCOPE GAP (gate-enforced)

CR ID: CR-ASES-B1-WU-D-001
Project: ASES-B1-WU-D — Correlation Envelope
(relates to the repository's real, canonical task `docs/governance/CURRENT_TASK.md`,
`ASES-REV3-PHASE1-GOV`)
Requester: Hermes session (Claude Sonnet 5), on behalf of the Founder's explicit
WU-D authorization directive, "ASES-B1 — WU-D Correlation Envelope", this session
Date: 2026-12-15

## 1. Existing approved decision

The canonical `docs/governance/CURRENT_TASK.md` (`ASES-REV3-PHASE1-GOV`)'s
`Files/modules allowed`, as of this CR, is:

`docs/governance/**, enforcement/adapters/ases-agent/**, scripts/ases_gate.py,
tests/test_ases_gate.py, ases-manifest.json, enforcement/adapters/hermes/ases_hermes_hook.py,
enforcement/adapters/hermes/README.md, enforcement/adapters/agent_provider_contract/provider_adapter.py,
enforcement/adapters/agent_provider_contract/tests/test_provider_adapter.py,
enforcement/adapters/token_efficiency/evidence.py, enforcement/adapters/token_efficiency/tests/test_persistence.py`

(the last two pairs added for WU-B and WU-C respectively, this session). It
does not list any of the four paths WU-D needs.

## 2. Proposed change

Add exactly these four literal file paths to `Files/modules allowed` (not a
glob, per the now three-times-used repository precedent):

- `enforcement/adapters/agent_provider_contract/README.md` — documents the
  optional `correlation` object (WU-D's own named scope item,
  `MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` line 122: "Update
  `enforcement/adapters/agent_provider_contract/README.md`").
- `enforcement/adapters/agent_provider_contract/tests/test_usage.py` — new
  regression tests proving `validate_usage` accepts/ignores `correlation` when
  present (existing file, tracked, currently clean; new tests only, 17
  existing tests left unmodified).
- `enforcement/adapters/token_efficiency/tests/test_aggregator.py` — new
  regression tests proving `usage_signature`/`resolve_request` ignore
  `correlation` when present (existing file, tracked; new tests only).
- `enforcement/adapters/token_efficiency/tests/test_workflow.py` — one new
  end-to-end test proving the full aggregate→evaluate pipeline produces an
  identical decision whether or not input records carry `correlation`
  (existing file, tracked; new test only, 7 existing tests left unmodified).

No adapter implementation file (`claude_adapter.py`, `provider_adapter.py`) is
proposed for modification by this CR — see §5 for why.

This CR does not implement the change itself — it is submitted for Founder
decision, consistent with this session's own Founder directive §2: "Prepare a
narrow Change Request... STOP and await separate Founder approval to apply the
amendment. Do not bypass the governance gate or modify `CURRENT_TASK.md`
without that approval." The Agent has not edited `CURRENT_TASK.md`.

## 3. Reason

Demonstrated, not hypothetical: a no-op `patch` on
`enforcement/adapters/agent_provider_contract/README.md` (old_string ==
new_string, to probe the gate without changing content) was refused:

```
ASES GOVERNANCE BLOCKED (verified workspace):
FINDINGS:
  [TASK_SCOPE_VIOLATION] enforcement/adapters/agent_provider_contract/README.md:
  changed path is not covered by Files/modules allowed
RESULT: BLOCKED (1 finding(s)). Do not implement until these are resolved.
```
File verified unchanged on disk; the same structural gap applies to the other
three paths (none are in the current `Files/modules allowed` list).

## 4. Schema discrepancy check (mission §4 requirement)

Verified directly: `enforcement/adapters/agent_provider_contract/schemas/
usage.json:8` already has `"additionalProperties": true`. `validation.py`'s
`validate_usage` (L184-235) iterates only `USAGE_REQUIRED`/`USAGE_CORE`/
`USAGE_OPTIONAL`/`raw_ref` — it has no `for k in obj: if k not in known: raise`
loop (unlike `validate_request`'s `config` check, L65-68, which does reject
unknown keys). **No schema or validator change is required or proposed.** The
documented `additionalProperties: true` assumption in
`USAGE_DATA_FLOW.md`/the roadmap is confirmed true by direct inspection, not
assumed.

## 5. Adapter-modification scope decision

The WU-D directive permits modifying adapters "only where the approved WU-D
design requires them to populate the optional correlation metadata." The
roadmap's own scope statement (`MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` line
115-116) says only that "adapters that choose to populate it" may do so — it
does not require any specific adapter to populate `correlation` now, and the
roadmap's own "Files/modules expected" list (lines 122-124) names only the
README and new tests, not `claude_adapter.py` or `provider_adapter.py`. No
concrete design obligates `ClaudeCliAdapter` to populate `correlation` in this
Work Unit. Accordingly, **this CR proposes no adapter-file changes** — the
field remains schema-level, additive, and adapter-population-optional, exactly
as the approved design states. This keeps scope minimal and avoids
"unrelated refactoring" (directive §5).

## 6. Technical readiness (not gated on this CR, verified by direct source inspection)

Traced each of the three functions WU-D must prove ignore `correlation`:

- `aggregator.usage_signature` (`aggregator.py:27-30`): builds a tuple from
  named `.get()` calls on `request_id`, `work_unit_id`, `provider_id`, the 4
  core metrics, and 2 optional metrics only. A `correlation` key's presence or
  absence cannot change this tuple — it is never read.
- `aggregator.resolve_request` (`aggregator.py:61-76`): compares records only
  via `usage_signature()` — inherits the same guarantee.
- `evaluator.evaluate` (`evaluator.py:72-119`): never receives a raw
  `ases-usage/1` record at all — its `usage_input` parameter is the aggregate's
  `m3_input` dict (`scope`, `work_unit_id`, `completeness`, `total_tokens`,
  `total_cost_usd`, `evidence_refs`), which `aggregator.aggregate` (L179-186)
  builds without ever reading `correlation`. The field structurally cannot
  reach `evaluate`.
- `validation.validate_usage` (`validation.py:184-235`): has no
  reject-unknown-keys loop (confirmed by contrast with `validate_request`,
  which does have one) — an extra `correlation` key is silently accepted.

This is stronger evidence than a runtime probe for a "value is never read by
name" property, but the actual new regression tests (§2) will still exercise
it directly end-to-end once this CR is decided.

## 7. Alternatives considered and rejected

- **A dedicated WU-D task record.** Rejected for the same structural reason as
  every prior CR this session: the live hook's `_run_gate` has no `--task`
  override; it always resolves to this one canonical file.
- **Weakening or disabling the hook.** Rejected — explicitly prohibited by this
  session's own directive.
- **Modifying adapters anyway "to be thorough."** Rejected per §5 — not
  required by the approved design, and modifying production adapter code to
  merely document an already-true guarantee would be unrelated scope
  expansion.

## 8. Rollback plan

Remove the four added literal path entries from `Files/modules allowed`. Revert
the four files (one doc, three test files with only additive new tests) with a
plain git revert — no schema, validator, or adapter behavior to undo.

## 9. Risks and mitigations

- Scope creep: mitigated — exactly four literal paths, matching the roadmap's
  own named scope plus the three test files the three named functions
  structurally require.
- Self-authorization: mitigated — §10 is left blank for the Founder; no
  implementation proceeds and `CURRENT_TASK.md` is not edited until an
  explicit Founder decision is recorded here, per this session's own directive.

## 10. Founder decision

- Approved / Rejected / Deferred: **Approved**
- Approved scope: Exactly the four literal file paths proposed in §2 — not a
  directory-wide glob:
  - `enforcement/adapters/agent_provider_contract/README.md`
  - `enforcement/adapters/agent_provider_contract/tests/test_usage.py`
  - `enforcement/adapters/token_efficiency/tests/test_aggregator.py`
  - `enforcement/adapters/token_efficiency/tests/test_workflow.py`
- Conditions: Preserve all other fields of `docs/governance/CURRENT_TASK.md`
  verbatim; implement only within the approved WU-D scope; do not modify
  adapter implementation, schema, deduplication identity, `request_id`
  semantics, aggregation scope, evaluator semantics, currency handling, or
  unrelated files; add regression tests proving `correlation` is ignored by
  `usage_signature`, `resolve_request`, and `evaluate`; this authorization
  does not extend to WU-E through WU-H.
- Approval evidence: Founder directive "FOUNDER AUTHORIZATION — CR-WU-D-SCOPE
  §10 APPROVED" (this session, 2026-12-15): "Founder explicitly approves
  applying the exact CURRENT_TASK.md scope amendment documented in
  CHANGE_REQUEST-WU-D-SCOPE.md. Authorized paths — exactly these four: [the
  four paths above]." — this explicitly authorizes the Agent to apply (not
  merely propose) the amendment.

Rules (restated from precedent): a commit, a passing check, or silence is not
Founder approval. This section is populated only with the Founder's own
explicit, quoted decision text — never inferred, never self-approved.

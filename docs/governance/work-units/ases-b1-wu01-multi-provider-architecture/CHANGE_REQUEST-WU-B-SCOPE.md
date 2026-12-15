# CHANGE REQUEST — ASES-B1-WU-B SCOPE GAP (gate-enforced)

CR ID: CR-ASES-B1-WU-B-001
Project: ASES-B1-WU-B — ProviderAdapter Contract/Interface Implementation
(relates to the repository's real, canonical task `docs/governance/CURRENT_TASK.md`,
`ASES-REV3-PHASE1-GOV`)
Requester: Hermes session (Claude Sonnet 5), on behalf of the Founder's explicit
WU-B implementation authorization directive, "ASES-B1-WU-B — ProviderAdapter
Protocol Implementation", this session
Date: 2026-12-15

## 1. Existing approved decision

The repository's real, canonical, gate-enforced authorization is
`docs/governance/CURRENT_TASK.md` (Task ID `ASES-REV3-PHASE1-GOV`, Status:
Authorized). Its `Files/modules allowed` is:

`docs/governance/**, enforcement/adapters/ases-agent/**, scripts/ases_gate.py,
tests/test_ases_gate.py, ases-manifest.json, enforcement/adapters/hermes/ases_hermes_hook.py,
enforcement/adapters/hermes/README.md`

(the last two entries were added by the prior `CR-ASES-HERMES-001`, approved
2026-11-23 — see `docs/governance/work-units/ases-hermes-integration/
CHANGE_REQUEST-001.md` §8). It does not list
`enforcement/adapters/agent_provider_contract/**` or any other path WU-B needs
to write to. That record is explicitly protected per the same precedent (the
Founder's instruction that it "must remain unchanged" without a separate,
explicit act); the Agent has no authority to edit it unilaterally.

## 2. Proposed change

Add exactly these two literal file paths to `docs/governance/CURRENT_TASK.md`'s
`Files/modules allowed` field (not a directory-wide glob, per the precedent's own
lesson in §8 of `CHANGE_REQUEST-001.md`: "exact files, not a directory-wide glob,
so no future file added under that path is silently pre-authorized"):

- `enforcement/adapters/agent_provider_contract/provider_adapter.py`
- `enforcement/adapters/agent_provider_contract/tests/test_provider_adapter.py`

No other field of `CURRENT_TASK.md` would change. No other ASES-REV3-PHASE1-GOV
content, decision, or constraint is affected.

This CR does not implement the change itself — it is submitted for Founder
decision. The Agent will not edit `CURRENT_TASK.md` even if this CR is Approved;
the Founder or an explicitly authorized lead should make the edit, or explicitly
instruct the Agent to make this single, narrow edit as a distinct, separately
authorized act.

## 3. Reason

A concrete, demonstrated problem, not hypothetical: the live ASES↔Hermes
enforcement hook (`enforcement/adapters/hermes/ases_hermes_hook.py`,
`pre_tool_call` on `write_file`/`patch`/`terminal`, `fail_closed: true`)
correctly and automatically ran `scripts/ases_gate.py check` against the
canonical task's scope and **refused** the Agent's `write_file` attempt at
`enforcement/adapters/agent_provider_contract/provider_adapter.py` — the exact,
Founder-approved WU-B deliverable location named in the WU-B directive §3.1:

```
ASES GOVERNANCE BLOCKED (source project root /mnt/d/AI/ASES-DeepSeek; verified workspace):
...
FINDINGS:
  [TASK_SCOPE_VIOLATION] enforcement/adapters/agent_provider_contract/provider_adapter.py:
  changed path is not covered by Files/modules allowed
  fix TASK_SCOPE_VIOLATION: The changed path is outside Files/modules allowed.
  Stop or obtain a new task authorization.
RESULT: BLOCKED (1 finding(s)).
```

Verified directly this session: the file was **not** created on disk after the
refused `write_file` call (`ls` confirms `No such file or directory`), and
`git status`/`git diff --stat` are byte-identical before and after the attempt
— the hook's `fail_closed` behavior genuinely prevented the write rather than
partially applying it.

This is not a bug in the hook; it is the hook correctly doing its job. The gap
is that the Founder's WU-B authorization was given directly to this session and
was never reflected in the repository's one canonical, gate-enforced task
record — exactly the same class of gap `CR-ASES-HERMES-001` already resolved
once for a different pair of files.

## 4. Alternatives considered and rejected

- **Leave WU-B blocked and do nothing.** This is the current, preserved state
  while this CR is pending — not rejected as a short-term state, but it leaves
  WU-B permanently unimplementable without resolution.
- **Create a second, separate work-unit task record claiming its own
  authority.** Rejected for the same reason as the prior CR: the live
  `ases_gate.py check` (invoked by the hook without an explicit `--task`
  override) reads only the single canonical `docs/governance/CURRENT_TASK.md`
  — a self-authored sibling record would not bind the real gate and would only
  obscure, not resolve, the gap.
- **Temporarily disable `fail_closed` or unregister the hook.** Rejected:
  weakens enforcement to avoid the very check it exists to perform; explicitly
  prohibited by both this repository's established precedent and the WU-B
  directive's own strict prohibitions (§9: do not bypass a check).
- **Write the new file somewhere already in scope (e.g. under
  `docs/governance/**`) instead of its approved location.** Rejected: the WU-B
  directive explicitly names
  `enforcement/adapters/agent_provider_contract/provider_adapter.py` as the
  required location (§3.1); placing executable adapter-contract code under
  `docs/governance/` would itself be an unapproved architectural deviation, not
  a real fix.

## 5. Rollback plan

Remove the two added literal path entries from `Files/modules allowed`. No other
state depends on them; the hook and gate require no code change to roll back,
since the paths are purely scope-list entries. The Protocol module and its test
file, once written, can also simply be deleted — they introduce no other
dependency (no adapter, schema, or shared module is modified).

## 6. Risks and mitigations

- Risk: scope creep via an ever-widening `Files/modules allowed`. Mitigation:
  this CR proposes exactly two literal file paths, matching exactly the two
  files the Founder's own WU-B directive already named, not a glob and not an
  open-ended directory grant.
- Risk: this CR itself could be seen as the Agent expanding its own authority.
  Mitigation: the CR is submitted for decision, not self-approved; §8 below is
  left blank for the Founder, and no implementation proceeds until it is filled
  in with the Founder's own verbatim approval evidence.
- Risk: granting this CR could be read as implicitly pre-authorizing WU-C
  through WU-H's own future file paths. Mitigation: explicitly not so — each
  of WU-C through WU-H would need its own separate scope resolution (its own CR
  or canonical-task amendment) when and if separately authorized; this CR
  covers only the two WU-B paths named above.

## 7. Technical readiness (not gated on this CR)

The `ProviderAdapter`/`ProviderAdapterWithRawEvidence` Protocol design itself
was independently verified this session, outside the repository (a throwaway
probe script, `~/.hermes/cache/scratch/wu_b_protocol_probe.py`, executed via
`python3`, not written into or affecting this repository): a `typing.Protocol`
decorated `@runtime_checkable`, with the optional `capture_raw_evidence` method
expressed as a **separate**, additively-inheriting Protocol
(`ProviderAdapterWithRawEvidence(ProviderAdapter, Protocol)`), correctly
satisfies every requirement in WU-B §3.3:
- The real, unmodified `ClaudeCliAdapter` (imported live from
  `enforcement/adapters/claude-cli/claude_adapter.py`) structurally satisfies
  `ProviderAdapter` (`isinstance(...) == True`) with zero code changes.
- The same real adapter does **not** satisfy the extended
  `ProviderAdapterWithRawEvidence` Protocol (`isinstance(...) == False`),
  confirming the optional method is never silently treated as required.
- A deliberately incomplete class (missing `execute`/`normalize_usage`) fails
  `ProviderAdapter` conformance (`isinstance(...) == False`), confirming the
  structural check correctly rejects incomplete implementations rather than
  passing everything.
This means implementation can begin immediately once this CR (or an equivalent
scope resolution) is decided — no further design investigation is needed.

## 8. Founder decision

- Approved / Rejected / Deferred: **Approved**
- Approved scope: Exactly the two literal file paths proposed in §2 — not a
  directory-wide glob:
  - `enforcement/adapters/agent_provider_contract/provider_adapter.py`
  - `enforcement/adapters/agent_provider_contract/tests/test_provider_adapter.py`
    (verified against the existing repository convention — the sibling tests
    `test_contract.py` and `test_usage.py` already live at
    `enforcement/adapters/agent_provider_contract/tests/`; this is not a guessed
    path)
- Conditions: Preserve all other fields of `docs/governance/CURRENT_TASK.md`
  verbatim; do not touch `ASES-REV3-PHASE1-GOV`'s Objective, Status, Project, or
  any other field; no ASES Core change; implement only the agreed
  `ProviderAdapter` contract (§3 of the WU-B directive), nothing else; this
  authorization does not extend to WU-C through WU-H.
- Approval evidence: Founder directive "FOUNDER AUTHORIZATION — ASES-B1 WU-B
  GOVERNANCE REMEDIATION & PROVIDERADAPTER IMPLEMENTATION" (this session,
  2026-12-15), §1: "Founder approves completion of the narrowly scoped
  governance remediation required to unblock ASES-B1-WU-B — ProviderAdapter
  Protocol. This authorization covers: 1. Inspecting and resolving the
  governance authorization mismatch. 2. Preparing and applying the minimum
  valid governance amendment or controlled task transition. 3. Implementing the
  ProviderAdapter Protocol after governance authorization is verified. 4.
  Running the required tests, regression checks, governance checks, and final
  review." — this explicitly authorizes the Agent to apply (not merely propose)
  the narrow amendment, satisfying this CR's own §2 condition that such an edit
  requires "the Founder or an explicitly authorized lead... or explicitly
  instruct the Agent to make this single, narrow edit as a distinct, separately
  authorized act."

## 9. Mechanism selection record (Founder's Option A / Option B question)

The Founder's authorization directive required determining, with evidence,
whether Option A (amendment to the active, unrelated canonical task) or Option
B (a dedicated task record / controlled transition) is the repository's
actual, supported mechanism, and explicitly warned not to assume Option A is
automatically valid.

**Selected: Option A**, on this evidence:
- Constitution Điều 33 (Change Control) requires only the standard CR fields
  and explicit Founder approval for any scope change — it imposes no
  requirement that an amendment's subject matter relate to the host task's own
  Objective.
- Direct, already-accepted precedent exists in this exact repository:
  `docs/governance/work-units/ases-hermes-integration/CHANGE_REQUEST-001.md`
  §8 (approved 2026-11-23) added two literal paths to this same canonical
  task's `Files/modules allowed` for "the ASES × Hermes adapter, a **separate**,
  Founder-approved integration effort" — explicitly unrelated to
  `ASES-REV3-PHASE1-GOV`'s own ases-agent-authentication objective — while
  leaving that task's Objective/Status/Project untouched. This CR follows the
  identical, now-twice-used pattern.
- Option B was rejected as not merely unnecessary but **ineffective**: the live
  enforcement hook (`enforcement/adapters/hermes/ases_hermes_hook.py`,
  `_gate_script`/`_run_gate`) invokes `scripts/ases_gate.py check` with no
  `--task` override anywhere in its code path — it always resolves to the one
  canonical `docs/governance/CURRENT_TASK.md`. A dedicated WU-B task record
  (e.g. a new `docs/governance/work-units/ases-b1-wu01-multi-provider-
  architecture/CURRENT_TASK.md`) would not be read by the live hook at all —
  exactly the same disclosed limitation already documented for this folder's
  own WU-A/WU01 records ("this record is this Work Unit's own authorization
  evidence and scope declaration; it is not, by itself, a `ases_gate.py`-
  enforced authorization of this repository's default gate invocation").
  Creating one would not resolve the live block.
- No third mechanism was invented; the gate's enforcement logic itself was not
  weakened, bypassed, or disabled — only its data input (the allowed-paths
  list) gained exactly two new literal entries, applied by the Agent under this
  session's explicit, in-advance Founder authorization (§1 above), consistent
  with `CR-ASES-HERMES-001`'s own stated precondition for such an edit.

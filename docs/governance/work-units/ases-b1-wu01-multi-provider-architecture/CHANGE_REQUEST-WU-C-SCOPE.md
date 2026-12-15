# CHANGE REQUEST — ASES-B1-WU-C SCOPE GAP (gate-enforced)

CR ID: CR-ASES-B1-WU-C-001
Project: ASES-B1-WU-C — Evidence Concurrency Hardening
(relates to the repository's real, canonical task `docs/governance/CURRENT_TASK.md`,
`ASES-REV3-PHASE1-GOV`)
Requester: Hermes session (Claude Sonnet 5), on behalf of the Founder's explicit
WU-C authorization directive, "ASES-B1 — WU-B Closure & WU-C Execution
Authorization", this session
Date: 2026-12-15

## 1. Existing approved decision

The canonical `docs/governance/CURRENT_TASK.md` (`ASES-REV3-PHASE1-GOV`)'s
`Files/modules allowed`, as of this CR, is:

`docs/governance/**, enforcement/adapters/ases-agent/**, scripts/ases_gate.py,
tests/test_ases_gate.py, ases-manifest.json, enforcement/adapters/hermes/ases_hermes_hook.py,
enforcement/adapters/hermes/README.md, enforcement/adapters/agent_provider_contract/provider_adapter.py,
enforcement/adapters/agent_provider_contract/tests/test_provider_adapter.py`

(the last two entries added for WU-B via `CHANGE_REQUEST-WU-B-SCOPE.md`, approved
2026-12-15, this session). It does not list
`enforcement/adapters/token_efficiency/**`.

## 2. Proposed change

Add exactly these two literal file paths to `Files/modules allowed` (not a
glob, per the now twice-used repository precedent):

- `enforcement/adapters/token_efficiency/evidence.py`
- `enforcement/adapters/token_efficiency/tests/test_persistence.py`

These are exactly the two paths the WU-C roadmap entry
(`MULTI_PROVIDER_IMPLEMENTATION_ROADMAP.md` §"WU-C — Evidence Concurrency
Hardening", lines 81-106) names under "Files/modules expected" — not guessed.
`test_persistence.py` already exists and is tracked
(introduced by the M4 commit `cd9fba40...`, currently clean); WU-C modifies it
by *adding* new adversarial test classes, leaving its 9 existing tests
unmodified.

This CR does not implement the change itself — it is submitted for Founder
decision, consistent with this session's own Founder directive: "If the
canonical governance mechanism does not validly authorize WU-C paths, stop and
prepare a narrow Change Request." The Agent will not edit `CURRENT_TASK.md`
unless and until explicitly instructed to apply this CR (mirroring
`CR-ASES-HERMES-001` §2 and `CR-ASES-B1-WU-B-001` §2's own stated precondition
for such an edit).

## 3. Reason

Demonstrated, not hypothetical: attempting the real WU-C edit
(`patch` on `enforcement/adapters/token_efficiency/evidence.py`) was refused by
the live `ases_hermes_hook.py` → `scripts/ases_gate.py check`:

```
ASES GOVERNANCE BLOCKED (verified workspace):
FINDINGS:
  [TASK_SCOPE_VIOLATION] enforcement/adapters/token_efficiency/evidence.py:
  changed path is not covered by Files/modules allowed
RESULT: BLOCKED (1 finding(s)). Do not implement until these are resolved.
```
Verified: the file is unchanged on disk (`git diff --stat` for this path is
empty).

## 4. Alternatives considered and rejected

- **A dedicated WU-C task record.** Rejected for the same structural reason as
  WU-B's CR: the live hook's `_run_gate` invokes `ases_gate.py check` with no
  `--task` override anywhere in its code — it always resolves to this one
  canonical file. A separate record would not be read by the live gate.
- **Weakening or disabling the hook.** Rejected — explicitly prohibited by this
  session's own directive ("Do not bypass enforcement").
- **Placing the hardened module somewhere already in scope.** Rejected — WU-C's
  own approved design (`USAGE_DATA_FLOW.md` §4.3) names
  `evidence.persist_json`'s existing location as the target; moving it would
  itself be an unapproved architectural change, not a real fix.

## 5. Technical readiness (not gated on this CR)

A full hardened design (Option A: exclusive lock via atomic `O_CREAT|O_EXCL`
file creation — chosen specifically because, unlike `fcntl.flock`/
`msvcrt.locking`, CPython implements `O_CREAT|O_EXCL` atomically on *both*
POSIX and Windows, avoiding this repository's own previously-disclosed
flock-vs-Windows divergence risk; Option B: atomic write via unique temp file +
`fsync` + `os.replace`) was built and verified **outside** this repository
(`~/.hermes/cache/scratch/wu_c_probe/`, not part of this repo, not a
deliverable):

- Single-writer case: return contract, file format, and `.sha256` sidecar are
  unchanged; no stray `.lock`/`.tmp-*` files remain after a clean write.
- The existing `test_write_failure_surfaced` scenario (a blocking file forces
  `os.makedirs` to fail) still raises `OSError` — unchanged, since this happens
  before lock acquisition.
- 40 real Python threads racing `persist_json` with the **same** name and
  **identical** content converge on exactly one valid, hash-correct file with
  no corruption and no leftover lock/temp artifacts.
- 12 real threads racing with the **same** name but **differing** content each
  produce a distinct, independently loadable, hash-correct path (the existing
  digest-suffix disambiguation logic, now race-free because it is evaluated
  and written under one lock) — none overwrite or corrupt another's record.
- 8 real **OS processes** (via `multiprocessing.Process`, not threads) racing
  the same name/content converge safely on one valid file — proving this is
  not merely a GIL-cooperative result.

Disclosed limitations (not resolved by this probe, flagged honestly):
- Windows-specific execution was **not** actually run (this session's
  environment is WSL/Linux); the `O_CREAT|O_EXCL` atomicity claim for Windows
  rests on CPython/Win32 documentation, not an executed Windows test in this
  session.
- A crash while holding the lock leaves a stale `.lock` file with no automatic
  recovery (no heartbeat/lease) — consistent with WU-C's explicit "no general
  self-healing" scope boundary, but a genuine residual operational risk for a
  future Founder decision if it becomes relevant.

## 6. Rollback plan

Remove the two added literal path entries from `Files/modules allowed`. The
implementation itself (once applied) can be reverted to the current
plain-write `persist_json`/unextended `test_persistence.py` with a plain git
revert of those two files — no evidence file format or `.sha256` convention
changes to undo.

## 7. Risks and mitigations

- Scope creep: mitigated by proposing exactly the two literal paths the
  roadmap already named, not a glob.
- Self-authorization: mitigated — this CR's §8 is left blank for the Founder;
  no implementation proceeds, and `CURRENT_TASK.md` is not edited, until an
  explicit Founder decision is recorded here.

## 8. Founder decision

- Approved / Rejected / Deferred: **Approved**
- Approved scope: Exactly the two literal file paths proposed in §2 — not a
  directory-wide glob:
  - `enforcement/adapters/token_efficiency/evidence.py`
  - `enforcement/adapters/token_efficiency/tests/test_persistence.py`
- Conditions: Preserve all other fields of `docs/governance/CURRENT_TASK.md`
  verbatim; do not alter `ASES-REV3-PHASE1-GOV`'s Objective or unrelated Status
  fields or unrelated allowed paths; harden only `persist_json`'s critical
  section (exclusive lock + atomic replace); preserve existing evidence file
  format, `.sha256` format/contract, `load_json` behavior, digest
  disambiguation, existing error propagation (including `os.makedirs`
  failures); add new tests without modifying or deleting the 9 existing
  `test_persistence.py` tests; no database migration; this authorization does
  not extend to WU-D through WU-H.
- Approval evidence: Founder directive "ASES-B1 — WU-C Governance Amendment,
  Implementation & Verification" (this session, 2026-12-15), §1: "The Founder
  explicitly approves: `CHANGE_REQUEST-WU-C-SCOPE.md`; the exact two
  implementation paths specified in that CR; Hermes applying the minimum valid
  governance amendment to canonical `docs/governance/CURRENT_TASK.md`;
  implementation and verification of WU-C after the governance gate passes.
  This is explicit authorization for WU-C only." — this explicitly authorizes
  the Agent to apply (not merely propose) the amendment, satisfying this CR's
  own precondition for such an edit.

Rules (restated from precedent): a commit, a passing check, or silence is not
Founder approval. This section is populated only with the Founder's own
explicit, quoted decision text — never inferred, never self-approved.

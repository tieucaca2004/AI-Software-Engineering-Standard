# ASES adapter for Hermes Agent

Status: technical implementation, synchronized with the live, real-session-tested
hook (see Git history / the ASES × Hermes work unit for exact evidence). This is
**not** a Founder acceptance of official ASES adoption or release approval — see
`docs/governance/work-units/ases-hermes-integration/` for that distinction.
`docs/governance/CURRENT_TASK.md`'s `Files/modules allowed` explicitly authorizes
exactly these two files (added by Change Control, see
`docs/governance/work-units/ases-hermes-integration/CHANGE_REQUEST-001.md`).

This directory is the Hermes-specific piece of ASES enforcement, built per
the three Founder-locked objectives (Hermes adapter, governance integration,
enforcement integration). It adds nothing to, and copies nothing from, the
authoritative `CONSTITUTION.md` or the governance scripts under `scripts/`;
it only leads Hermes to them and calls them.

## 1. How Hermes is led to the authoritative ASES documents (Objective 1)

Hermes Agent already auto-loads a repository's `AGENTS.md` (cwd-only
discovery, same contract Claude Code/Codex use) into its system prompt on
every session started in that directory -- see Hermes's own
`references/project-context-files.md`. This repository's root `AGENTS.md`
already carries the ASES mandatory-reading instructions (Constitution,
`docs/PROJECT_ADOPTION.md`, `docs/ENFORCEMENT_MODEL.md`,
`docs/LIFECYCLE_GATES.md`, Project Context, Approved Decisions, Current
Task, and running `ases_gate.py check`).

**No new file is required for this**, and none was created: duplicating
that content into a Hermes-specific file would itself violate the
"no second copy of the Constitution / no divergent instruction set" rule
this adapter exists to uphold. The same is true for any ASES-adopted
project that already followed `docs/PROJECT_ADOPTION.md` section 4 (it
creates/append-only an `AGENTS.md`) -- Hermes rides that file with zero
additional configuration.

This is Layer A in `docs/ENFORCEMENT_MODEL.md` terms: prompt-level, not
technically enforced. Verified with a real `hermes` session in this
workspace correctly identifying the Constitution, Project Context and
current task, and separately verified by successfully spawning a fresh
`hermes chat` session in this repository once the scope amendment below
was in place.

## 2. Governance integration (Objective 2)

Objective 2 is satisfied the same way any ASES governance integration is
satisfied: the `AGENTS.md` instructions require reading Project Context,
Approved Decisions and the Authorized Current Task, and running
`ases_gate.py check`, before any implementation task -- this is identical
to what Claude Code / Codex already do in this repository, now also true
for Hermes sessions via the same file. What Hermes adds on top is the
technical backstop in section 3 below, so governance does not rest on
prompt compliance alone.

**Self-authorization boundary, found and documented (not fixed in code --
see Known limitations):** `ases_gate.py`'s scope check is a pure path-glob
match with no special case excluding the task record itself. A task whose
`Files/modules allowed` includes `docs/governance/**` (the normal pattern)
mechanically also covers `docs/governance/CURRENT_TASK.md`, so nothing in
the gate's own logic stops an operation from rewriting its own
authorization. The only thing preventing that in this project is explicit
Founder instruction and human review of `docs/governance/**` changes, not
a technical control in this adapter or in `ases_gate.py`.

## 3. Enforcement bridge (Objective 3)

`ases_hermes_hook.py` in this directory is a Hermes **shell hook**
(`pre_tool_call` + `post_tool_call`), Hermes's documented, genuinely
blocking extension point (see Hermes's own
`website/docs/user-guide/features/hooks.md`, "Shell Hooks" /
`pre_tool_call`). It is not a prompt instruction: Hermes calls it before
every `terminal`, `write_file` and `patch` tool call and can hard-block
the call -- confirmed with real, executed tool calls (not just
`hermes hooks test`), including hash-verified blocked mutations.

### 3.1 Workspace identification

Confirmed defect and fix: Hermes's shell-hook payload's `cwd` field is set
to `Path.cwd()` of the firing process (`agent/shell_hooks.py`,
`_payload_fields()`, v0.23.3) -- under a persistent gateway this is the
gateway's own launch directory, not the project actually being worked in.
The hook resolves the real workspace via, in priority order: (1) an
absolute `write_file`/`patch` target path, (2) the session's real `cwd`
looked up through the supported `hermes sessions export --session-id <id>`
CLI (confirmed to correctly track the real per-session directory), (3) the
raw, known-unreliable `cwd` field as an explicitly-labelled last resort.

### 3.2 Terminal command classification

`ases_gate.py --legacy-collect` checks the whole working tree, which is
correct for "is this project in a clean, authorized state" but was
originally wired to run on *every* `terminal` call, which blocked harmless
read-only commands (`git status`, etc.) whenever *any* unrelated file was
out of scope. The hook now classifies a `terminal` command as "cannot
mutate the project" (skipping the gate entirely) only for a single simple
command (no `;`, `|`, `&`, redirection, backtick or `$(` outside quotes --
quote-aware, so `matcher: "terminal|write_file|patch"` does not itself
trigger the full check) whose base command is a well-known read-only tool,
a narrow set of Hermes self-management subcommands confined to
`$HERMES_HOME`, or a single-target mutating command (`rm`/`mv`/`cp`/etc.)
whose argument(s) all resolve outside the project root. Everything else
still runs the full, unchanged, fail-closed check.

Two further rules, both added after real-session defects (see section 5):

- **The command's own targets are checked, not just current drift.** For
  `rm`, `mv`, `cp`, `mkdir`, `touch`, `rmdir` and `tee`, the paths the
  command is about to act on are passed to the gate as the changed-file
  set, so a destructive command aimed at an out-of-scope path is blocked
  *before* execution. Without this, `rm docs/governance/PROJECT_CONTEXT.md`
  passed pre-execution on a clean tree, because at check time the file was
  still intact -- pre-execution blocking that never looks at the target is
  not pre-execution blocking.
- **Deleting ASES's own scratch is exempt.** `rm` of a `.ases-*.json`
  scratch file inside the project is allowed, so an agent can always clean
  up a stray baseline; no other deletion gets this shortcut.

### 3.3 DSH-pattern post-hoc verification

`docs/governance/ASES_DSH_INTEGRATION_REPORT.md` documents ASES's existing
reference integration (the ases-agent/"DSH" adapter): baseline capture
before an execution, delta computation and scope validation after, via
`ases_gate.py baseline` / `ases_gate.py check --baseline` -- there,
performed by a human/operator around each execution, and explicitly
documented as "No command interception / pre-write prevention
(post-execution detection only)." This hook reuses those exact two
subcommands automatically: after a `pre_tool_call` ALLOW, it captures a
baseline keyed by the tool call's own id; `post_tool_call` computes the
real delta and logs one of `verified_in_scope` / `verified_out_of_scope` /
`not_applicable_not_git` / `not_applicable_no_call_id` /
`verification_error` / `anomaly_baseline_missing` to the audit log. This
is detection and evidence, matching DSH's own documented limitation -- it
does **not** block anything (Hermes ignores `post_tool_call` return
values), and it is a supplement to the pre-execution block, never a
replacement.

A baseline required for this verification that cannot be captured (gate
script error, timeout, non-zero exit) **blocks the mutation itself** --
confirmed and regression-tested. The one case that does not block is a
non-git project root, which mirrors `ases_gate.py`'s own graceful
handling of that case, not a failure.

Baseline scratch lives in the project root as `.ases-*.json` and is hidden
from git through `.git/info/exclude` (git's own mechanism for local-only
ignores -- never committed, never touching the project's `.gitignore`).
This is load-bearing, not cosmetic: the gate collects drift with `git
ls-files --others --exclude-standard`, so a visible baseline made the hook
block itself; see section 5. The hook also invokes the gate with `python
-B` so gate runs cannot leave `__pycache__` drift behind.

Every decision is written to the audit log and the events are
distinguishable: `pre_tool_call_allowed`, `pre_tool_call_blocked` (with
`reason` = `gate_check_failed` or `baseline_capture_*`), `tool_call_result`
(with `post_hoc_scope_check` = `verified_in_scope` / `verified_out_of_scope`
/ `not_applicable_*` = skipped / `not_applicable_blocked` = the call never ran /
`verification_error` / `anomaly_baseline_missing` = failed),
plus `swept_stale_baseline` and `baseline_git_exclude_added`.

### 3.4 What it does, per invocation

1. Reads the hook's stdin JSON payload.
2. If `tool_name` is not `terminal` / `write_file` / `patch`, silent no-op.
3. Resolves the real workspace (3.1). No ASES root found -> silent no-op,
   so ordinary, non-ASES Hermes sessions are never affected.
4. For `terminal`, classifies the command (3.2); a classified-safe command
   also no-ops without calling the gate at all.
5. Runs the project's own, unmodified `ases_gate.py check`, precisely
   scoped to the one target path for `write_file`/`patch`, or via
   `--legacy-collect` otherwise.
6. A non-zero exit blocks the call with the gate's own findings shown to
   the model.
7. On ALLOW, captures a DSH-pattern baseline (3.3); a required-but-failed
   capture blocks the call.
8. `post_tool_call` verifies the real delta against that baseline and logs
   the result (tool name, root, reliability, status, session id -- no
   secrets, no raw tool content) to `~/.hermes/logs/ases-governance-audit.log`.

No governance logic, identity algorithm or schema is reimplemented here;
the hook is a thin bridge to the existing `ases_gate.py`.

### Install

Run from this repository (adjust the destination for a different Hermes
profile via `$HERMES_HOME`):

```bash
mkdir -p ~/.hermes/agent-hooks
cp enforcement/adapters/hermes/ases_hermes_hook.py ~/.hermes/agent-hooks/ases_hermes_hook.py
chmod +x ~/.hermes/agent-hooks/ases_hermes_hook.py

hermes config set hooks.pre_tool_call \
"- matcher: \"terminal|write_file|patch\"
  command: \"python3 ~/.hermes/agent-hooks/ases_hermes_hook.py\"
  timeout: 20
  fail_closed: true"

hermes config set hooks.post_tool_call \
"- matcher: \"terminal|write_file|patch\"
  command: \"python3 ~/.hermes/agent-hooks/ases_hermes_hook.py\""
```

Only `hermes config set` was used to touch `config.yaml` -- it was never
hand-edited, per Hermes's own hard invariant.

The first time each hook fires in an interactive `hermes chat`/`hermes rl`
session, Hermes will ask for one-time consent for that `(event, command)`
pair (see **Known limitations** below); approve it, or set
`HERMES_ACCEPT_HOOKS=1` / `--accept-hooks` / `hooks_auto_accept: true` for
non-interactive surfaces (gateway, cron, CI).

### Verify it loaded

```bash
hermes hooks list
hermes hooks doctor
hermes hooks test pre_tool_call --for-tool write_file \
  --payload-file <(printf '{"args": {"path": "/absolute/in-scope/path"}}')
```

`hermes hooks test` fires the real, installed hook and prints the parsed
decision without executing the underlying tool -- useful for diagnosis,
but this work unit's evidence also includes real, executed tool calls
(hash-verified blocked mutations, a real fresh `hermes chat` session),
which `hooks test` alone does not provide.

### Rollback

```bash
hermes config unset hooks.pre_tool_call
hermes config unset hooks.post_tool_call
rm -f ~/.hermes/agent-hooks/ases_hermes_hook.py
# optional: hermes hooks revoke "python3 $HOME/.hermes/agent-hooks/ases_hermes_hook.py"
```

`config.yaml`'s `hooks:` block was empty/commented before install, so
`unset` restores that prior state exactly. No other Hermes configuration,
skill, plugin or MCP server is touched by install or rollback.

## 4. Known limitations (read before relying on this)

- **Consent gap.** A shell hook only runs after Hermes's one-time
  interactive consent prompt is accepted (or one of the three documented
  bypasses is set). If nobody ever answers that prompt, the hook is simply
  never registered, and Hermes silently falls back to prompt-only
  (Layer A) governance for that profile.
- **Tool coverage, confirmed by inspection of Hermes's own tool dispatch,
  not assumed.** Enforced and independently verified in real sessions:
  `terminal`, `write_file`, `patch`. `execute_code`'s *internal* calls to
  `write_file`/`patch`/`terminal` are covered too: the sandbox stubs are
  limited to `SANDBOX_ALLOWED_TOOLS` and dispatch back through
  `model_tools.handle_function_call` -> `_pre_dispatch_guards` ->
  `_dispatch_pre_tool_call_hooks` (`tools/code_execution_rpc.py`
  `_default_dispatch`). That link is **code-traced only**, not
  independently executed. **Not enforced**: the outer `execute_code` call
  itself and any raw `open()`/`subprocess` inside it -- `code_execution_tool.py`
  states outright that "arbitrary Python never passes through
  terminal()/DANGEROUS_PATTERNS" -- and likewise `browser_exec`,
  `browser_cdp`, `computer_use`, `kanban_*`, delegated-agent operations and
  other MCP tools, whose names are not in this hook's `matcher`.
- **Adoption ordering.** A project that installs the ASES snapshot *before*
  creating its governance records makes itself unauthorizable: the gate
  correctly refuses every write (including the writes that would create
  `docs/governance/CURRENT_TASK.md`) until those records exist. Create the
  records first, or commit the adoption under an explicitly scoped
  adoption task -- this is fail-closed behaviour working as designed, but
  it is easy to hit.
- **One local git-metadata write.** The hook appends `.ases-*` to
  `.git/info/exclude` on first baseline capture. It is local-only and
  never committed, and it is logged as `baseline_git_exclude_added`; if it
  cannot be written the hook logs `baseline_git_exclude_unavailable` and
  continues (degraded, not silent).
- **Self-authorization boundary.** See section 2 above: the gate's own
  scope check does not technically prevent an operation from rewriting the
  task record that grants it permission, because `Files/modules allowed`
  patterns are evaluated with no special case for the task file's own
  path. Not fixed here (would require a change to `ases_gate.py`, out of
  this adapter's authorized scope); disclosed so it is not mistaken for a
  guarantee this adapter does not provide.
- **Document gate, not cognition gate.** Exactly as
  `docs/ENFORCEMENT_MODEL.md` already states about `ases_gate.py`: this
  bridge proves the required governance documents exist, are internally
  consistent, and that the touched path is in scope. It cannot prove the
  model read or understood them, and it cannot prove a self-declared
  Founder approval is genuine.
- **Baseline-sweep heuristic.** The 900-second stale-baseline cleanup is a
  time-based heuristic, not a proof that an operation has finished; a
  pathological case could in theory still exceed it. Concurrent operations
  cannot collide, since each baseline file name is unique per tool call.
- **Hermes version coupling.** The hook JSON wire protocol and
  `fail_closed` semantics documented here were verified against Hermes
  Agent v0.23.3. Re-verify with `hermes hooks test` after any Hermes
  upgrade before trusting this bridge again.
- This adapter does not claim ASES has been officially adopted into any
  project, and does not claim this integration itself has been accepted
  by the Founder -- see
  `docs/governance/work-units/ases-hermes-integration/APPROVED_DECISIONS.md`.

## 5. Defects found and fixed during real-session validation

Every defect below was found by running real `hermes` sessions against a
disposable governed project, not by reading the code, and each one defeated
the integration's own purpose until it was fixed.

| # | Defect (symptom) | Root cause | Fix |
|---|---|---|---|
| 1 | A fresh, authorized session could never get a green gate: `[TASK_SCOPE_VIOLATION] .ases-hermes-baseline-<id>.json` | The hook's own baseline file was visible to `git ls-files --others`, which the gate uses for scope enforcement -- the hook blocked itself | Baselines hidden via `.git/info/exclude` (`_ensure_baseline_excluded`) |
| 2 | Following `AGENTS.md` (run the gate) wedged the repo permanently; even `rm` of the stray file was blocked | The gate's fix hint invites `ases_gate.py baseline --output` into the work tree; the exclude pattern covered only the hook's own filename, and any deletion was itself gated | Shared `.ases-*` scratch convention + `_command_is_ases_scratch_cleanup()` so ASES scratch can always be removed |
| 3 | `rm docs/governance/PROJECT_CONTEXT.md` was **ALLOWED** pre-execution | `terminal` only evaluated current drift, never the command's intended target | `_command_target_relpaths()` -> gate `--changed-files` with the real targets |
| 4 | Blocked operations left no audit trace | `_handle_pre_tool_call` returned blocks without logging | `pre_tool_call_blocked` / `pre_tool_call_allowed` audit events with reason and targets |
| 5 | Gate runs left `__pycache__` drift in the project | Subprocesses inherited bytecode writing | `python -B` for every gate invocation |
| 6 | Every blocked call also logged `anomaly_baseline_missing`, drowning a status that must mean a real anomaly | Hermes fires `post_tool_call` even for blocked calls; verification then ran with no baseline | `status == "blocked"` short-circuits to `not_applicable_blocked` |

Defect 3 is the most consequential: it means the earlier claim of
"pre-execution blocking" was only true for `write_file`/`patch`, which
declare their target explicitly. For `terminal` it was drift-detection
mislabelled as prevention until this fix.

In each case the failing behaviour was first observed in a real session,
reproduced deterministically, fixed, and re-tested -- synthetic payloads
(`hermes hooks test`, or piping a JSON payload straight into the hook) were
used only to pin down the exact branch, never as the primary evidence.


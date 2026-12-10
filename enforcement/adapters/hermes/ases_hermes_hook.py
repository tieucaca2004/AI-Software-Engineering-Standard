#!/usr/bin/env python3
"""ASES <-> Hermes Agent enforcement bridge.

This script is registered as a Hermes Agent shell hook (see README.md in this
directory for install steps). It speaks Hermes's documented hook JSON wire
protocol on stdin/stdout and, for tool calls that can change files or run
commands, calls the EXISTING ASES governance gate (`ases_gate.py check`) --
it does not reimplement any governance logic, identity algorithm or schema.

CONFIRMED PROTOCOL LIMITATION, AND HOW IT IS ACTUALLY FIXED:
  Hermes's own `agent/shell_hooks.py` (`_payload_fields()`, v0.23.3) sets the
  payload's `cwd` field to `Path.cwd()` -- the OS working directory of
  whatever process is firing the hook at that instant -- not the per-session
  resolved workspace. Under a persistent gateway, `cwd` is pinned to the
  gateway's own launch directory, not the project a `hermes` CLI invocation
  is actually working in. Also confirmed: real `write_file`/`patch` calls
  from the model carry a RELATIVE `tool_input.path`.

  Fix: Hermes's own canonical session store DOES record the correct
  per-session `cwd` (confirmed via `hermes sessions export --format jsonl
  --session-id <id> -`, a supported, documented CLI command). The hook
  payload already carries `session_id`, so this script looks the real cwd up
  through that CLI before falling back to anything weaker. Resolution order:
    1. An ABSOLUTE `tool_input.path` (write_file/patch) -- cwd-independent.
    2. The session's real `cwd` via `hermes sessions export`.
    3. The raw, unreliable payload `cwd` field, last resort, EXPLICITLY
       labelled "unverified".

WHOLE-TREE SCOPE CHECK WAS TOO BROAD FOR `terminal` -- FIXED HERE:
  `ases_gate.py --legacy-collect` checks the ENTIRE working tree's git drift
  against the task's allowed scope, which is correct for "is this project in
  a clean, authorized state" but wrong as a gate on every single `terminal`
  call: it blocked read-only commands (e.g. `git status`) just because some
  UNRELATED pre-existing untracked file was out of scope, regardless of what
  the command itself does. This script now:
    - Classifies `terminal` commands conservatively. A command is treated as
      "cannot mutate the project" (and skips the gate entirely) only if it
      is a single simple command (no `;`, `|`, `&`, redirection, backtick,
      or `$(` -- any of those forces the full check) whose base command is
      either (a) a well-known read-only inspection tool (ls/cat/grep/git
      status|diff|log|..., hermes hooks list|doctor|test, hermes config
      get|show|check, hermes sessions list|export, etc.), or (b) one of a
      narrow, explicit set of Hermes's own self-management subcommands
      (`hermes config set|unset`, `hermes hooks revoke`) that are, by
      Hermes's own documented design, confined to `$HERMES_HOME` and never
      write into a project working tree.
    - For a handful of common single-target mutating commands (`rm`, `mv`,
      `cp`, `mkdir`, `touch`, `rmdir`) whose path argument(s) all resolve
      OUTSIDE the detected project root, the check is also skipped -- e.g.
      `rm ~/.hermes/agent-hooks/some-other-script.py` does not need the
      project's gate at all.
    - Everything else -- any ambiguous, chained, or genuinely in-project
      mutating command -- still runs the full, unchanged, fail-closed check
      exactly as before. This is a heuristic over the literal command
      string, not a sandbox: a sufficiently obfuscated command could evade
      it (see README.md "Known limitations"). It narrows false positives;
      it never weakens the check for a command that IS classified as a
      potential project mutation, and it never disables `fail_closed`.
  `write_file`/`patch` are unaffected by this section -- they are always
  treated as mutations of their declared target path.

DSH-PATTERN POST-HOC VERIFICATION (reused, not invented):
  `docs/governance/ASES_DSH_INTEGRATION_REPORT.md` documents ASES's own
  reference integration (the ases-agent/"DSH" adapter): baseline capture
  before an execution, delta computation and scope validation after, via
  `ases_gate.py baseline` / `ases_gate.py check --baseline` -- performed
  there by a human/operator around each execution, explicitly documented
  as "No command interception / pre-write prevention (post-execution
  detection only)." This script reuses those exact two subcommands
  automatically: after a `pre_tool_call` ALLOW, it captures a baseline
  keyed by the tool call's own id; `post_tool_call` then computes the
  real delta against it and logs `verified_in_scope` /
  `verified_out_of_scope` / `skipped` to the audit log. This is detection
  and evidence, matching DSH's own documented limitation -- it does NOT
  block anything (Hermes ignores `post_tool_call` return values), and it
  is a supplement to the pre-execution block above, not a replacement.

D6-B: TERMINAL ROOT RESOLUTION COULD SILENTLY SKIP ENFORCEMENT WHEN THE
SESSION'S PERSISTED `cwd` WENT STALE -- FIXED HERE (DTA-002-A-D6 runtime
investigation, see
AI-Ecosystem/reports/DTA-002-A-D6-RUNTIME-INVESTIGATION-AND-REMEDIATION.md):
  `_resolve_root()`'s `terminal` branch relied exclusively on
  `_session_cwd_via_hermes()` -- the session's PERSISTED cwd snapshot.
  Confirmed by direct runtime reproduction (three independent trials: a
  heredoc, a heredoc with the shell cwd independently re-verified via
  `pwd`, and a fully isolated single-line `echo > file` with cwd verified
  by a separate preceding call) that this snapshot can remain stale across
  dozens of subsequent `cd` operations within one long-running session,
  while the shell's actual, live working directory had long since moved
  into a governed project. When the stale snapshot did not resolve to any
  ASES root, `_resolve_root` returned `None` and `_handle_pre_tool_call`
  took its by-design, UNLOGGED pass-through: no gate ever ran, no audit
  entry was written, for a command that was, in fact, writing straight
  into a governed project.
  Fix: `_terminal_absolute_write_targets()` extracts any ABSOLUTE write
  target(s) directly from the command text/tokens (reusing the existing
  `_parse_redirections` and `_PATH_ARG_COMMANDS` logic -- no new parsing
  invented) and `_resolve_root` tries `_find_ases_root()` against those
  FIRST, before ever consulting session cwd. `_find_ases_root` itself is
  unchanged and still requires the real CONSTITUTION.md + gate-script
  markers, so an arbitrary absolute path can never manufacture an
  unauthorized root -- this can only narrow which already-legitimate root
  is selected, never invent one. Exactly one distinct resolved root wins;
  zero or more than one distinct root falls through, unchanged, to the
  existing session-cwd-based resolution.
  Diagnostic companion: when `tool_name == "terminal"` and root resolution
  still fails after the above, `_handle_pre_tool_call` now emits a
  dedicated `terminal_root_unresolved` audit event (no raw command text,
  no secrets) so this state is observable instead of silent. It does NOT
  change the enforcement decision for that case -- a terminal command that
  genuinely has nothing to do with any ASES project remains the documented
  no-op it always was; this makes that specific, previously-invisible
  state visible, nothing more.

Other scope notes (see README.md "Known limitations" for the full list):
  - Only fires after Hermes's one-time shell-hook consent (or
    hooks_auto_accept/--accept-hooks). If consent was never granted, this
    script never runs and Hermes falls back to prompt-only governance.
  - Outside an ASES-governed directory this hook is a deliberate no-op.
  - `fail_closed: true` is required on the `pre_tool_call` registration.
  - Tool coverage is limited to `terminal`, `write_file`, `patch` -- see
    README.md "Tool coverage audit" (code_execution, browser automation,
    other MCP tools are NOT covered).
"""
import datetime
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

GOVERNED_TOOLS = {"terminal", "write_file", "patch"}
GATE_TIMEOUT_SECONDS = 20
SESSION_LOOKUP_TIMEOUT_SECONDS = 8
BASELINE_GITIGNORE_PATTERN = ".ases-*"
# All ASES-managed scratch (the hook's per-call baselines, baselines a
# human/agent creates with `ases_gate.py baseline --output`, and the hook's
# transient --changed-files list). Deliberately one shared convention so
# ASES scratch can never be mistaken for project drift -- see
# _command_is_ases_scratch_cleanup() and _ensure_baseline_excluded().

# --- terminal command classification -----------------------------------

_RISKY_TERMINAL_CHARS = set(";|&><`\n")

_SAFE_EXACT_COMMANDS = {
    "pwd", "whoami", "id", "uname", "date", "env", "printenv", "hostname",
    "ls", "cat", "head", "tail", "wc", "grep", "egrep", "fgrep",
    "sha256sum", "sha1sum", "md5sum", "file", "stat", "ps", "df", "du",
    "which", "type", "echo", "true", "false", "sleep",
}
_SAFE_GIT_SUBCOMMANDS = {
    "status", "diff", "log", "show", "rev-parse", "blame", "ls-files",
    "describe", "shortlog", "cat-file", "ls-tree",
}
# Hermes's own CLI, read-only subcommands (never write into a project tree).
_SAFE_HERMES_SUBCOMMAND_PREFIXES = {
    ("--version",),
    ("config", "get"), ("config", "show"), ("config", "check"),
    ("hooks", "list"), ("hooks", "doctor"), ("hooks", "test"),
    ("sessions", "list"), ("sessions", "export"),
    ("gateway", "status"), ("doctor",),
}
# Hermes's own CLI, mutating subcommands known, by Hermes's own documented
# design, to write only under $HERMES_HOME -- narrow and explicit on
# purpose; anything else falls through to the full check.
_SAFE_HERMES_SELF_MUTATION_PREFIXES = {
    ("config", "set"), ("config", "unset"), ("hooks", "revoke"),
}
# Commands whose path-argument(s) can be checked against the project root
# for the "doesn't touch the project at all" shortcut.
_PATH_ARG_COMMANDS = {"rm", "mv", "cp", "mkdir", "touch", "rmdir"}


def _strip_leading_cd(command):
    """`cd <dir> && <rest>` is an extremely common, always-safe prefix --
    `cd` only changes the invoking shell's own directory, it never touches
    the filesystem. If `command` is exactly that shape (one `&&`, the first
    half a clean two-token `cd <arg>`), return `<rest>` for classification
    in its place. Any other shape (more than one `&&`, anything odd in the
    `cd` half) is returned unchanged, so it still forces the full check."""
    parts = command.split("&&")
    if len(parts) != 2:
        return command
    cd_part, rest = parts[0].strip(), parts[1].strip()
    if any(ch in _RISKY_TERMINAL_CHARS for ch in cd_part):
        return command
    try:
        cd_tokens = shlex.split(cd_part)
    except ValueError:
        return command
    if len(cd_tokens) != 2 or cd_tokens[0] != "cd":
        return command
    return rest


def _command_has_risky_shell_syntax(command):
    """True if `command` contains shell chaining/redirection/substitution
    syntax this classifier refuses to reason about. Quote-aware: a
    metacharacter that is genuinely inert because it sits inside a quoted
    string (e.g. the `|` inside `"terminal|write_file|patch"`, a common
    matcher value) does not by itself force the full check -- POSIX shells
    treat `;`, `|`, `&`, `>`, `<` and newline as literal once quoted. A
    backtick or `$(` command substitution is always risky, even inside
    double quotes, because the shell still executes those. An unbalanced
    quote also forces the full check (refuse to guess)."""
    quote = None
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if c == "`":
            return True
        if c == "$" and i + 1 < n and command[i + 1] == "(":
            return True
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"' and i + 1 < n:
                i += 1
        else:
            if c in ("'", '"'):
                quote = c
            elif c in ";|&><\n":
                return True
        i += 1
    return quote is not None


def _tokenize_simple_command(command):
    """Tokens for a single simple command, or None if it cannot be safely
    classified (risky shell syntax, multiple commands, or a parse error).
    None always means "run the full check", never "safe"."""
    if not command:
        return None
    command = _strip_leading_cd(command)
    if _command_has_risky_shell_syntax(command):
        return None
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    return tokens or None


def _strip_hermes_profile_flag(rest):
    if len(rest) >= 2 and rest[0] in ("-p", "--profile"):
        return rest[2:]
    return rest


def _command_may_mutate_project(tokens):
    """True if `tokens` might write inside the governed project (fail
    closed: True on anything not confidently classified as safe)."""
    if not tokens:
        return True
    base = os.path.basename(tokens[0])

    if base in _SAFE_EXACT_COMMANDS:
        return False
    if base == "find":
        return any(t in ("-delete", "-exec", "-execdir", "-fprintf") for t in tokens)
    if base == "git" and len(tokens) >= 2:
        return tokens[1] not in _SAFE_GIT_SUBCOMMANDS
    if base == "hermes":
        rest = tuple(_strip_hermes_profile_flag(tokens[1:]))
        safe_prefixes = _SAFE_HERMES_SUBCOMMAND_PREFIXES | _SAFE_HERMES_SELF_MUTATION_PREFIXES
        for prefix in safe_prefixes:
            if rest[: len(prefix)] == prefix:
                return False
        return True
    return True


def _command_is_ases_scratch_cleanup(tokens, root, session_cwd):
    """True only for a deletion of ASES's own scratch baselines.

    DEADLOCK FOUND BY REAL OPERATION: `ases_gate.py check` refuses to run
    without `--baseline`/`--changed-files`/`--legacy-collect`, and its own
    fix hint invites an agent to run `ases_gate.py baseline --output
    .ases-baseline-<id>.json`. That file lands in the work tree, is
    untracked, and is not covered by the task's allowed paths -- so every
    subsequent mutating call was blocked, INCLUDING the `rm` that would
    have removed it. A fresh, fully authorized session irrecoverably wedged
    its own repository by following the gate's documented advice, and the
    only exits available to it were governance bypasses (env-prefixing the
    command, editing the hook) -- exactly what must never be the easy path.

    Fix: allow `rm`/`rm -f` when EVERY target is an `.ases-*` JSON scratch
    file inside the project root. Such a deletion can only remove ASES
    scratch state; it can never touch project content, and it cannot be
    used to launder a real deletion because tracked files and any file not
    matching the ASES scratch convention still run the full gate.
    """
    if not tokens or not root:
        return False
    if os.path.basename(tokens[0]) != "rm":
        return False
    args = [t for t in tokens[1:] if not t.startswith("-")]
    if not args:
        return False
    try:
        root_real = os.path.realpath(root)
    except OSError:
        return False
    base_dir = session_cwd or os.getcwd()
    for arg in args:
        name = os.path.basename(arg.rstrip("/"))
        if not (name.startswith(".ases-") and name.endswith(".json")):
            return False
        candidate = arg if os.path.isabs(arg) else os.path.join(base_dir, arg)
        try:
            candidate_real = os.path.realpath(os.path.expanduser(candidate))
        except OSError:
            return False
        if not (candidate_real == root_real
                or candidate_real.startswith(root_real + os.sep)):
            return False
    return True


def _command_target_relpaths(tokens, root, session_cwd):
    """Project-relative paths a path-argument command will create, move,
    overwrite or delete -- so scope can be checked BEFORE execution.

    DEFECT FOUND BY TESTING (not by reasoning): for `terminal` the hook
    only ever evaluated the CURRENT working-tree drift, never the command's
    intended target. So a destructive command aimed at an out-of-scope file
    -- verified with `rm docs/governance/PROJECT_CONTEXT.md` -- passed the
    pre-execution gate, because at check time that file was still present
    and unmodified. Pre-execution blocking that does not look at what the
    command is about to touch is not pre-execution blocking.

    Returns [] whenever the command cannot be modelled precisely (not a
    path-argument command, chained syntax, etc.); the caller then falls
    back to the full-tree check, which is the previous, fail-closed
    behaviour. Paths outside the project root are ignored here because
    `_command_targets_outside_project` already decided that case.
    """
    if not tokens or not root:
        return []
    base = os.path.basename(tokens[0])
    if base not in _PATH_ARG_COMMANDS and base != "tee":
        return []
    args = [t for t in tokens[1:] if not t.startswith("-")]
    rels = []
    for arg in args:
        candidate = arg if os.path.isabs(arg) else os.path.join(session_cwd or os.getcwd(), arg)
        rel = _safe_relpath(candidate, root)
        if rel and rel not in rels:
            rels.append(rel)
    return rels


def _read_redirect_token(s, j):
    """Read a (possibly quoted) shell-redirection target starting at index `j`.

    Returns (token, next_index, complete, unsafe). `unsafe` is True for a target
    containing shell-expansion syntax (`$`, backtick) this parser cannot resolve,
    so the caller can fail closed instead of guessing.
    """
    n = len(s)
    out = []
    i = j
    quote = None
    while i < n:
        c = s[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < n:
                out.append(s[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
                i += 1
                continue
            out.append(c)
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            out.append(s[i + 1])
            i += 2
            continue
        if c in " \t;|&<>()":
            break
        out.append(c)
        i += 1
    token = "".join(out)
    return token, i, quote is None, ("$" in token or "`" in token)


def _parse_redirections(command):
    """Return (targets, ambiguous) for shell OUTPUT redirections in `command`.

    Quote-aware. Handles `> path`, `>> path`, `1> path`, `2> path`, `&> path`;
    skips file-descriptor duplications (`2>&1`, `>&2`); input redirection (`<`)
    is not a write and is ignored. Any construct this parser cannot resolve
    precisely is reported in `ambiguous` so the caller fails closed rather than
    silently bypassing enforcement.
    """
    targets, ambiguous = [], []
    i, n = 0, len(command)
    quote = None
    while i < n:
        c = command[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < n:
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            i += 2
            continue
        if c == ">":
            append = i + 1 < n and command[i + 1] == ">"
            j = i + 2 if append else i + 1
            while j < n and command[j] in " \t":
                j += 1
            if j >= n:
                ambiguous.append("redirection with no target")
                i = j
                continue
            if command[j] == "&":
                # fd duplication (`2>&1`, `>&2`) -- not a file target
                k = j + 1
                while k < n and (command[k].isalnum() or command[k] in "-"):
                    k += 1
                i = k
                continue
            if command[j] == "(":
                ambiguous.append("process-substitution target")
                i = j
                continue
            token, ni, complete, unsafe = _read_redirect_token(command, j)
            if not complete or unsafe or not token:
                ambiguous.append("unparseable redirection target near %r" % command[j:j + 24])
                i = ni
                continue
            targets.append(token)
            i = ni
            continue
        i += 1
    return targets, ambiguous


def _redirection_target_relpaths(command, root, session_cwd):
    """Project-relative OUTPUT-redirection targets, evaluated BEFORE the shell runs.

    Returns (rels, escapes, ambiguous):
    - `rels`: targets resolving INSIDE the governed root -- passed to the gate's
      changed-file set so its scope check sees them pre-execution.
    - `escapes`: RELATIVE targets resolving outside the root (e.g.
      `> ../outside.txt`) -- a path-escape attempt the caller blocks.
    - `ambiguous`: constructs this parser cannot resolve -- the caller blocks.
    An ABSOLUTE target outside the root (e.g. `/dev/null`, `/tmp/log`) is a
    deliberate host path, not a project escape, and is left alone (documented).
    """
    targets, ambiguous = _parse_redirections(command)
    rels, escapes = [], []
    base_dir = session_cwd or os.getcwd()
    for target in targets:
        is_abs = os.path.isabs(target)
        candidate = target if is_abs else os.path.join(base_dir, target)
        rel = _safe_relpath(candidate, root)
        if rel:
            if rel not in rels:
                rels.append(rel)
        elif not is_abs:
            escapes.append(target)
    return rels, escapes, ambiguous


def _command_targets_outside_project(tokens, root, session_cwd):
    """For a small set of single-target mutating commands, True only when
    every path-like argument confidently resolves OUTSIDE `root`. False
    (meaning "run the full check") on any doubt -- unknown flag, missing
    root, or an argument that can't be resolved safely."""
    if not tokens or not root:
        return False
    base = os.path.basename(tokens[0])
    if base not in _PATH_ARG_COMMANDS:
        return False
    args = [t for t in tokens[1:] if not t.startswith("-")]
    if not args:
        return False
    try:
        root_real = os.path.realpath(root)
    except OSError:
        return False
    base_dir = session_cwd or os.getcwd()
    for arg in args:
        candidate = arg if os.path.isabs(arg) else os.path.join(base_dir, arg)
        try:
            candidate_real = os.path.realpath(os.path.expanduser(candidate))
        except OSError:
            return False
        if candidate_real == root_real or candidate_real.startswith(root_real + os.sep):
            return False
    return True


def _terminal_absolute_write_targets(command, tokens):
    """Absolute filesystem paths this terminal command would write to,
    extracted directly from the command text/tokens -- independent of any
    session-tracked working directory. See the D6-B docstring section at
    the top of this file for the full story. Reuses `_parse_redirections`
    and the same `_PATH_ARG_COMMANDS`/`tee` base-command check
    `_command_target_relpaths` already uses; invents no new parsing.
    Only ABSOLUTE targets are returned -- a relative target cannot identify
    a root without already knowing the cwd, so it is left to the existing
    session-cwd-based resolution exactly as before. Never raises.
    """
    out = []
    if ">" in command:
        redir_targets, _ambiguous = _parse_redirections(command)
        out.extend(t for t in redir_targets if os.path.isabs(t))
    if tokens:
        base = os.path.basename(tokens[0])
        if base in _PATH_ARG_COMMANDS or base == "tee":
            out.extend(
                t for t in tokens[1:]
                if not t.startswith("-") and os.path.isabs(t)
            )
    return out


# --- ASES root discovery and gate invocation ----------------------------


def _find_ases_root(start_dir):
    """Walk up from start_dir to find an ASES-governed project root.

    Returns (root_path, kind): "source" (this standard's own repo, root
    CONSTITUTION.md + scripts/ases_gate.py), "adopted" (a project that
    vendored the snapshot under docs/governance/ases/), or (None, None).
    """
    try:
        current = os.path.realpath(start_dir)
    except OSError:
        return None, None
    if not os.path.isdir(current):
        return None, None
    for _ in range(25):
        gate_source = os.path.join(current, "scripts", "ases_gate.py")
        constitution_source = os.path.join(current, "CONSTITUTION.md")
        if os.path.isfile(gate_source) and os.path.isfile(constitution_source):
            return current, "source"
        gate_adopted = os.path.join(
            current, "docs", "governance", "ases", "scripts", "ases_gate.py"
        )
        constitution_adopted = os.path.join(
            current, "docs", "governance", "ases", "CONSTITUTION.md"
        )
        if os.path.isfile(gate_adopted) and os.path.isfile(constitution_adopted):
            return current, "adopted"
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return None, None


def _gate_script(root, kind):
    if kind == "source":
        return os.path.join(root, "scripts", "ases_gate.py")
    return os.path.join(root, "docs", "governance", "ases", "scripts", "ases_gate.py")


def _safe_relpath(path, root):
    if not path:
        return None
    try:
        rel = os.path.relpath(os.path.realpath(path), root)
    except (OSError, ValueError):
        return None
    rel = rel.replace("\\", "/")
    if rel.startswith("..") or rel in ("", "."):
        return None
    return rel


def _session_cwd_via_hermes(session_id, profile):
    """Look up the session's real cwd via the supported `hermes sessions
    export` CLI. Returns the cwd string, or None if unavailable -- never
    raises."""
    if not session_id:
        return None
    hermes_bin = shutil.which("hermes")
    if not hermes_bin:
        return None
    cmd = [hermes_bin]
    if profile and profile != "default":
        cmd += ["-p", profile]
    cmd += ["sessions", "export", "--format", "jsonl", "--session-id", session_id, "-"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=SESSION_LOOKUP_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    first_line = (proc.stdout or "").strip().splitlines()[:1]
    if not first_line:
        return None
    try:
        record = json.loads(first_line[0])
    except json.JSONDecodeError:
        return None
    cwd = record.get("cwd")
    return cwd if isinstance(cwd, str) and cwd.strip() else None


def _baseline_path(root, tool_call_id):
    if not tool_call_id:
        return None
    safe_id = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in tool_call_id)[:80]
    return os.path.join(root, ".ases-hermes-baseline-%s.json" % safe_id)


def _ensure_baseline_excluded(root, kind):
    """Hide baseline scratch files from git so the hook never manufactures
    drift in the very repository it is policing.

    ROOT CAUSE (found by real operation, not by reasoning): a baseline file
    written into the work tree is reported by `git ls-files --others
    --exclude-standard`, which is exactly what ases_gate.py uses for BOTH
    scope enforcement (`collect_git_changed_files`) and baseline snapshot
    collection (`_enumerate_snapshot`). So any gate run that happened while
    a baseline existed -- most importantly the agent itself running
    `ases_gate.py check`, which AGENTS.md instructs it to do -- saw the
    hook's own scratch file as an out-of-scope changed path and BLOCKED.
    The hook was blocking itself: a fresh Hermes session in a perfectly
    clean, fully authorized project could never get a green gate.

    `.git/info/exclude` is git's own mechanism for local-only ignores: it
    lives inside `.git`, is never committed, never modifies the project's
    tracked files or its `.gitignore`, and is honoured by `git status`,
    `git ls-files --others --exclude-standard` and hence by the gate.
    (Storing the baseline inside `.git/` itself is impossible --
    `ases_verify.resolve_inside` rejects any path with a '.git' component --
    so the file stays in the work tree and is hidden from git instead.)

    Best effort by design: if the exclude file cannot be written the
    baseline is still captured and verification still works; the caller
    logs the degraded state instead of silently pretending all is well.
    Returns True when the ignore is in place.
    """
    git_dir = os.path.join(root, ".git")
    if not os.path.isdir(git_dir):
        return False
    exclude = os.path.join(git_dir, "info", "exclude")
    try:
        existing = ""
        if os.path.isfile(exclude):
            with open(exclude, "r", encoding="utf-8", errors="replace") as fh:
                existing = fh.read()
        if BASELINE_GITIGNORE_PATTERN in existing:
            return True
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as fh:
            if existing and not existing.endswith("\n"):
                fh.write("\n")
            fh.write("# added by the ASES Hermes hook: per-tool-call scratch baselines\n")
            fh.write(BASELINE_GITIGNORE_PATTERN + "\n")
    except OSError:
        return False
    _log_audit(root, kind, {
        "event": "baseline_git_exclude_added",
        "pattern": BASELINE_GITIGNORE_PATTERN,
        "exclude_file": ".git/info/exclude",
    })
    return True


def _sweep_stale_baselines(root, kind, max_age_seconds=900):
    """Best-effort self-healing GC: a baseline file should live only
    between one tool call's pre_tool_call and post_tool_call. If
    post_tool_call never fires (a crashed Hermes turn, a hook timeout,
    Hermes itself not calling the event), the file would otherwise leak
    into the repository as untracked drift permanently -- confirmed to
    actually happen in this work unit (a stale
    `.ases-hermes-baseline-test-call.json` was found at the repo root and
    had to be cleaned up by hand).

    SAFETY FINDING (this round): the gap between capture and verification
    is bounded by the underlying TOOL's own run time, not by any hook
    timeout -- the hook finishes in well under a second either side; the
    real work happens in between. Hermes's own `terminal` tool documents a
    foreground cap of up to 600 seconds before a long-running command is
    converted to a tracked background process. The original 60-second
    threshold was therefore unsafe: it could delete the baseline for a
    perfectly legitimate, still-running operation. `max_age_seconds`
    defaults to 900 (600s documented terminal cap + a 300s margin for the
    gate/session-lookup subprocess overhead on a slow machine) --
    deliberately conservative, not tight.

    This remains a TIME-BASED HEURISTIC, not a guarantee. It cannot prove
    an operation has actually finished; it can only wait long enough that
    an abandoned file is very unlikely to still belong to anything running.
    A pathological case (a different, uncapped tool; an unusually slow
    gate run) could still in theory exceed even this margin -- that
    residual risk is accepted and disclosed, not hidden, because a fully
    certain alternative (e.g. checking whether the owning session/tool
    call is still alive) does not exist in the information this hook has
    access to without a larger mechanism this work unit is not authorized
    to build.

    Concurrent operations cannot interfere with each other regardless of
    this timing question: every baseline file name is already unique per
    `tool_call_id` (`_baseline_path`), so sweeping never confuses one
    operation's file for another's.

    Every file actually deleted here is logged to the existing audit log
    (auditability of cleanup actions), not silently discarded. Never
    raises; a failure here is not itself a governance decision.
    """
    try:
        now = __import__("time").time()
        for name in os.listdir(root):
            if not (name.startswith(".ases-hermes-baseline-") and name.endswith(".json")):
                continue
            full = os.path.join(root, name)
            try:
                age = now - os.path.getmtime(full)
                if age > max_age_seconds:
                    os.unlink(full)
                    _log_audit(root, kind, {
                        "event": "swept_stale_baseline",
                        "baseline_file": name,
                        "age_seconds": round(age, 1),
                        "max_age_seconds": max_age_seconds,
                    })
            except OSError:
                pass
    except OSError:
        pass


def _log_audit(root, kind, extra_fields):
    """Shared audit-log writer (also used by `_handle_post_tool_call`) so
    every record -- a tool-call result or a sweep action -- goes through
    the same path. Falls back to stderr if the log file itself cannot be
    written, so a logging failure is never silent."""
    hermes_home = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))
    log_path = os.path.join(hermes_home, "logs", "ases-governance-audit.log")
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "project_root": root,
        "project_kind": kind,
    }
    entry.update(extra_fields)
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except OSError as exc:
        sys.stderr.write(
            "ases-hermes-hook: audit log write failed (%r); entry was: %s\n"
            % (exc, json.dumps(entry))
        )


def _is_own_git_root(root):
    """Mirrors ases_gate.py's own `_is_own_git_root` check (not imported,
    since this script only shells out to ases_gate.py -- kept consistent
    deliberately so "not a git work tree" is classified the same way here
    as it already is inside the gate itself)."""
    try:
        proc = subprocess.run(
            ["git", "-C", root, "rev-parse", "--show-toplevel"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=SESSION_LOOKUP_TIMEOUT_SECONDS,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False
    if proc.returncode != 0:
        return False
    top = proc.stdout.decode("utf-8", "replace").strip()
    try:
        return os.path.normcase(os.path.realpath(top)) == os.path.normcase(os.path.realpath(root))
    except OSError:
        return False


def _capture_baseline(root, kind, tool_call_id):
    """DSH-pattern reuse: ases_gate.py already implements "baseline before,
    delta after" for the ases-agent adapter (see
    docs/governance/ASES_DSH_INTEGRATION_REPORT.md section 2 -- "Baseline
    Capture (ases_gate.py baseline) ... Delta Collection ... Scope
    Validation"). That pattern is operator-driven there (a human/script
    runs it around each execution); this reuses the exact same
    `ases_gate.py baseline`/`check --baseline` commands automatically.

    Returns one of:
      "captured"  -- baseline file written; post_tool_call can verify.
      "not_git"   -- root is not its own git work tree, exactly like
                     ases_gate.py's own graceful "scope check skipped: not
                     a git work tree" handling. NOT a failure; proceeds.
      "no_call_id" -- no tool_call_id was available to key the baseline;
                     the required-capture rule below cannot even attempt.
      "failed"    -- root IS a git work tree, a tool_call_id IS available,
                     but the `ases_gate.py baseline` command itself errored,
                     timed out, or exited non-zero. This is the case the
                     Founder's "must not proceed" rule targets: something
                     unexpected is wrong, so the caller must fail closed
                     rather than silently let the mutation through without
                     the compliance evidence it is supposed to produce.
    Never silently claims "captured" when it is not; the detail string is
    always preserved for the audit log, never discarded.
    """
    if not tool_call_id:
        return "no_call_id", "no tool_call_id in the hook payload"
    if not _is_own_git_root(root):
        return "not_git", "project root is not its own git work tree"
    _sweep_stale_baselines(root, kind)
    if not _ensure_baseline_excluded(root, kind):
        _log_audit(root, kind, {
            "event": "baseline_git_exclude_unavailable",
            "pattern": BASELINE_GITIGNORE_PATTERN,
            "detail": "could not add the baseline pattern to .git/info/exclude; "
                      "this baseline will be visible to git and may be reported "
                      "as out-of-scope drift by concurrent gate runs",
        })
    gate = _gate_script(root, kind)
    out_path = _baseline_path(root, tool_call_id)
    if not out_path:
        return "failed", "could not construct a baseline output path"
    if not os.path.isfile(gate):
        return "failed", "gate script not found at %s" % gate
    cmd = [sys.executable or "python3", "-B", gate, "baseline",
           "--project-root", root, "--work-unit", tool_call_id,
           "--output", os.path.basename(out_path)]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              timeout=GATE_TIMEOUT_SECONDS, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "failed", "baseline capture timed out after %ss" % GATE_TIMEOUT_SECONDS
    except OSError as exc:
        return "failed", "baseline capture failed to run: %r" % exc
    if proc.returncode != 0 or not os.path.isfile(out_path):
        detail = (proc.stdout or "").strip() or (proc.stderr or "").strip()
        return "failed", "baseline capture exited %s: %s" % (proc.returncode, detail[:500])
    return "captured", ""


def _verify_against_baseline(root, kind, tool_call_id):
    """Post-hoc DSH-style delta/scope verification against the baseline
    captured in `_capture_baseline`. Returns (status, detail). Never
    raises; never blocks (Hermes ignores `post_tool_call` return values) --
    this is detection and audit evidence, not prevention, and that
    distinction is never blurred in the returned status string:
      "verified_in_scope" / "verified_out_of_scope" -- the delta check ran
          and produced a real answer from the real gate.
      "not_applicable_not_git" -- capture legitimately never ran (mirrors
          ases_gate.py's own non-git handling); not an error.
      "not_applicable_no_call_id" -- same, for the no-call-id case.
      "verification_error" -- a baseline file exists but the `check
          --baseline` command itself errored or timed out: the result is
          genuinely unknown, and this is reported as unknown, never folded
          into either verified_in_scope or verified_out_of_scope.
      "anomaly_baseline_missing" -- `_capture_baseline` reported "captured"
          upstream (implying pre_tool_call allowed the mutation) but the
          baseline file is not here now. This should not happen; it is
          surfaced distinctly rather than silently treated as "skipped".
    """
    if not tool_call_id:
        return "not_applicable_no_call_id", ""
    if not _is_own_git_root(root):
        return "not_applicable_not_git", ""
    out_path = _baseline_path(root, tool_call_id)
    gate = _gate_script(root, kind)
    if not out_path or not os.path.isfile(out_path):
        return "anomaly_baseline_missing", (
            "pre_tool_call allowed this operation but no baseline file "
            "is present at verification time (tool_call_id=%r)" % tool_call_id
        )
    if not os.path.isfile(gate):
        return "verification_error", "gate script not found at %s" % gate
    try:
        cmd = [sys.executable or "python3", "-B", gate, "check", "--project-root", root,
               "--baseline", os.path.basename(out_path), "--work-unit", tool_call_id]
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              timeout=GATE_TIMEOUT_SECONDS, stdin=subprocess.DEVNULL)
        detail = (proc.stdout or "").strip()[-2000:]
        if "TASK_BASELINE_INVALID" in detail or "TASK_CHANGED_FILES_INVALID" in detail:
            # The delta/scope machinery itself could not produce a real
            # answer (corrupt baseline, collection failure) -- this is NOT
            # the same as "the change was out of scope"; conflating the two
            # would misrepresent an unknown result as a known violation.
            return "verification_error", detail
        status = "verified_in_scope" if proc.returncode == 0 else "verified_out_of_scope"
        return status, detail
    except subprocess.TimeoutExpired:
        return "verification_error", "verification timed out after %ss" % GATE_TIMEOUT_SECONDS
    except OSError as exc:
        return "verification_error", "verification failed to run: %r" % exc
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass


def _run_gate(root, kind, changed_rel_paths=None, use_legacy_collect=False):
    gate = _gate_script(root, kind)
    if not os.path.isfile(gate):
        return 1, "ASES governance gate script not found at %s" % gate

    if isinstance(changed_rel_paths, str):
        changed_rel_paths = [changed_rel_paths]
    changed_rel_paths = [p for p in (changed_rel_paths or []) if p]

    cmd = [sys.executable or "python3", "-B", gate, "check", "--project-root", root]
    changed_tmp = None
    try:
        if changed_rel_paths:
            fd, changed_tmp = tempfile.mkstemp(
                prefix=".ases-hermes-changed-", suffix=".txt", dir=root
            )
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("\n".join(changed_rel_paths) + "\n")
            cmd += ["--changed-files", os.path.basename(changed_tmp)]
        elif use_legacy_collect:
            cmd += ["--legacy-collect"]
        proc = subprocess.run(
            cmd,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=GATE_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return 1, "ASES governance gate timed out after %ss" % GATE_TIMEOUT_SECONDS
    except OSError as exc:
        return 1, "ASES governance gate failed to run: %r" % exc
    finally:
        if changed_tmp:
            try:
                os.unlink(changed_tmp)
            except OSError:
                pass

    message = (proc.stdout or "").strip() or (proc.stderr or "").strip()
    return proc.returncode, message


def _resolve_root(tool_name, tool_input, payload, terminal_tokens=None):
    """Resolve the ASES-governed root for this tool call.

    Returns (root, kind, reliability, changed_rel_path, session_cwd).
    reliability is "reliable" (absolute target path, command-derived
    absolute write target, or session-store cwd) or "unverified" (raw
    payload cwd, last resort).
    """
    if tool_name in ("write_file", "patch"):
        path = (tool_input or {}).get("path")
        if path and os.path.isabs(path):
            # P1-F-11 fix: walk up to the nearest existing parent
            # directory before calling _find_ases_root. _find_ases_root's
            # own `if not os.path.isdir(current):` check (line 553)
            # returns False for a non-existent directory and the
            # function returns (None, None) immediately, which would
            # cause _handle_pre_tool_call to silently return {} (no
            # audit event, no gate invocation) -- a confirmed
            # authorization bypass for write_file/patch calls whose
            # target's parent directory did not yet exist on disk.
            # Walking up is safe: _safe_relpath below still computes the
            # relative path from the ORIGINAL target (not the walked-up
            # dir), so the gate's scope check sees the real target path.
            start = os.path.dirname(path) or path
            while (start and start != os.path.dirname(start)
                   and not os.path.isdir(start)):
                start = os.path.dirname(start)
            root, kind = _find_ases_root(start)
            if root is not None:
                return root, kind, "reliable", _safe_relpath(path, root), None
            return None, None, "reliable", None, None

    session_cwd = _session_cwd_via_hermes(
        payload.get("session_id"), payload.get("profile")
    )

    if tool_name == "terminal":
        command = (tool_input or {}).get("command") or ""
        abs_targets = _terminal_absolute_write_targets(command, terminal_tokens)
        found_roots = set()
        for target in abs_targets:
            root, kind = _find_ases_root(os.path.dirname(target) or target)
            if root is not None:
                found_roots.add((root, kind))
        if len(found_roots) == 1:
            root, kind = next(iter(found_roots))
            return root, kind, "reliable", None, session_cwd
        # len == 0: no absolute target identified any ASES root -- fall
        # through. len > 1: the command's own absolute targets point at
        # more than one distinct, otherwise-legitimate ASES root -- cannot
        # be resolved safely from the command alone; fall through rather
        # than guess which one applies.

    if session_cwd:
        root, kind = _find_ases_root(session_cwd)
        if root is not None:
            changed_rel_path = None
            if tool_name in ("write_file", "patch"):
                path = (tool_input or {}).get("path")
                if path and not os.path.isabs(path):
                    changed_rel_path = _safe_relpath(
                        os.path.join(session_cwd, path), root
                    )
            return root, kind, "reliable", changed_rel_path, session_cwd
        return None, None, "reliable", None, session_cwd

    cwd_hint = payload.get("cwd") or os.getcwd()
    root, kind = _find_ases_root(cwd_hint)
    return root, kind, "unverified", None, cwd_hint


def _handle_pre_tool_call(payload):
    tool_name = payload.get("tool_name")
    if tool_name not in GOVERNED_TOOLS:
        return {}

    tool_input = payload.get("tool_input") or {}
    command = tool_input.get("command") or ""
    terminal_tokens = None
    if tool_name == "terminal":
        terminal_tokens = _tokenize_simple_command(command)
        if terminal_tokens is not None and not _command_may_mutate_project(terminal_tokens):
            return {}  # classified read-only / Hermes-self-management-only

    root, kind, reliability, changed_rel_path, session_cwd = _resolve_root(
        tool_name, tool_input, payload, terminal_tokens
    )
    if root is None:
        if tool_name == "terminal":
            # Option 2 (D6 remediation): make an unresolved-root terminal
            # call observable instead of silent. Does NOT change the
            # enforcement decision -- Hermes still receives `{}` (no
            # action) for this call, exactly as before; a terminal command
            # genuinely unrelated to any ASES project remains the
            # documented no-op it always was. No raw command text, no
            # secrets -- only derived, already-non-sensitive fields.
            _log_audit(None, None, {
                "event": "terminal_root_unresolved",
                "tool_name": tool_name,
                "workspace_reliability": reliability,
                "session_id": payload.get("session_id"),
                "session_cwd": session_cwd,
                "reason": "no_ases_root_resolved_for_terminal_command",
            })
        return {}

    gate_targets = [changed_rel_path] if changed_rel_path else []
    if tool_name == "terminal" and terminal_tokens is not None:
        if _command_is_ases_scratch_cleanup(terminal_tokens, root, session_cwd):
            return {}  # deleting ASES's own scratch baseline cannot touch project content
        if _command_targets_outside_project(terminal_tokens, root, session_cwd):
            return {}  # e.g. `rm <something entirely outside the project>`
        # Check what this command is actually about to touch, not just the
        # drift that happens to exist right now.
        gate_targets = _command_target_relpaths(terminal_tokens, root, session_cwd)
    if tool_name == "terminal" and ">" in command:
        # Shell OUTPUT redirection is a write path the simple-command tokenizer
        # deliberately refuses to model (`>` is "risky syntax" -> tokens None),
        # which is exactly why `echo nope > out-of-scope.txt` was previously
        # ALLOWED before execution and only caught post-hoc. Extract the
        # redirection targets quote-aware and feed every in-scope target to the
        # gate's changed-file set so its scope check runs BEFORE the shell does.
        redir_rels, redir_escapes, redir_ambiguous = _redirection_target_relpaths(
            command, root, session_cwd
        )
        if redir_ambiguous or redir_escapes:
            reason = "redirection_unparseable" if redir_ambiguous else "redirection_path_escape"
            detail = "; ".join(redir_ambiguous or redir_escapes)
            _log_audit(root, kind, {
                "event": "pre_tool_call_blocked",
                "tool_name": tool_name,
                "workspace_reliability": reliability,
                "reason": reason,
                "targets": redir_escapes,
                "session_id": payload.get("session_id"),
            })
            return {
                "action": "block",
                "message": (
                    "ASES GOVERNANCE BLOCKED (%s project root %s): cannot establish a "
                    "safe shell output-redirection target -- %s. Refusing to run a "
                    "potentially unauthorized write." % (kind, root, detail)
                ),
            }
        if redir_rels:
            gate_targets = sorted(set(gate_targets) | set(redir_rels))

    returncode, message = _run_gate(
        root, kind, gate_targets, use_legacy_collect=not gate_targets
    )
    if returncode == 0:
        tool_call_id = (payload.get("extra") or {}).get("tool_call_id")
        capture_status, capture_detail = _capture_baseline(root, kind, tool_call_id)
        if capture_status == "failed" or capture_status == "no_call_id":
            # Explicit Founder requirement: a mutation must not proceed if a
            # baseline required for its post-hoc verification cannot be
            # captured. "not_git" is excluded deliberately -- that mirrors
            # ases_gate.py's own graceful handling of a non-git root, not an
            # unexpected failure, so it does not block.
            message = (
                "ASES GOVERNANCE BLOCKED (%s project root %s; baseline "
                "capture required for post-hoc verification could not "
                "be completed -- %s): %s"
                % (kind, root, capture_status, capture_detail[:1500])
            )
            _log_audit(root, kind, {
                "event": "pre_tool_call_blocked",
                "tool_name": tool_name,
                "workspace_reliability": reliability,
                "reason": "baseline_capture_" + capture_status,
                "targets": gate_targets,
                "session_id": payload.get("session_id"),
            })
            return {"action": "block", "message": message}
        _log_audit(root, kind, {
            "event": "pre_tool_call_allowed",
            "tool_name": tool_name,
            "workspace_reliability": reliability,
            "targets": gate_targets,
            "baseline": capture_status,
            "session_id": payload.get("session_id"),
        })
        return {}

    truncated = (message or "ASES governance gate blocked this action.")[:3500]
    tag = (
        "verified workspace"
        if reliability == "reliable"
        else "BEST-EFFORT/UNVERIFIED workspace signal -- see "
        "enforcement/adapters/hermes/README.md 'Known limitations'; a PASS "
        "in this mode would not have been a verified clearance either"
    )
    _log_audit(root, kind, {
        "event": "pre_tool_call_blocked",
        "tool_name": tool_name,
        "workspace_reliability": reliability,
        "reason": "gate_check_failed",
        "targets": gate_targets,
        "gate_exit_code": returncode,
        "session_id": payload.get("session_id"),
    })
    return {
        "action": "block",
        "message": "ASES GOVERNANCE BLOCKED (%s project root %s; %s):\n%s"
        % (kind, root, tag, truncated),
    }


def _handle_post_tool_call(payload):
    tool_name = payload.get("tool_name")
    if tool_name not in GOVERNED_TOOLS:
        return {}

    tool_input = payload.get("tool_input") or {}
    tokens = None
    if tool_name == "terminal":
        tokens = _tokenize_simple_command(tool_input.get("command") or "")
        if tokens is not None and not _command_may_mutate_project(tokens):
            return {}

    root, kind, reliability, _, session_cwd = _resolve_root(tool_name, tool_input, payload, tokens)
    if root is None:
        return {}
    if tokens is not None and _command_is_ases_scratch_cleanup(tokens, root, session_cwd):
        return {}

    extra = payload.get("extra") or {}
    if extra.get("status") == "blocked":
        # DEFECT FIXED: Hermes fires post_tool_call even when the call was
        # blocked, so verification ran against a baseline that was correctly
        # never captured and logged `anomaly_baseline_missing` -- 10 such
        # false entries observed in one afternoon of real use. That diluted
        # a status which must mean "something genuinely went wrong".
        _log_audit(root, kind, {
            "event": "tool_call_result",
            "tool_name": tool_name,
            "status": "blocked",
            "workspace_reliability": reliability,
            "session_id": payload.get("session_id"),
            "post_hoc_scope_check": "not_applicable_blocked",
            "post_hoc_detail": "",
        })
        return {}
    post_hoc_status, post_hoc_detail = _verify_against_baseline(
        root, kind, extra.get("tool_call_id")
    )
    _log_audit(root, kind, {
        "event": "tool_call_result",
        "tool_name": tool_name,
        "workspace_reliability": reliability,
        "status": extra.get("status"),
        "session_id": payload.get("session_id"),
        "post_hoc_scope_check": post_hoc_status,
        "post_hoc_detail": (
            post_hoc_detail[-400:]
            if post_hoc_status in ("verified_out_of_scope", "verification_error",
                                    "anomaly_baseline_missing")
            else ""
        ),
    })
    return {}


def main():
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError) as exc:
        sys.stderr.write("ases-hermes-hook: invalid stdin payload: %r\n" % exc)
        sys.exit(2)

    event = payload.get("hook_event_name")
    if event == "pre_tool_call":
        result = _handle_pre_tool_call(payload)
    elif event == "post_tool_call":
        result = _handle_post_tool_call(payload)
    else:
        result = {}

    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - deliberate: fail closed, never swallow
        sys.stderr.write("ases-hermes-hook: unhandled error: %r\n" % exc)
        sys.exit(1)

"""Durable ASES evidence storage with content-hash integrity.

Evidence is stored outside ephemeral temporary storage in a configurable evidence
directory (env ASES_EVIDENCE_DIR, default ~/.ases/evidence). Each persisted JSON gets a
`.sha256` sidecar so accidental corruption can be detected on retrieval.

The hash is an integrity check only — it is NOT proof of authenticity or protection
against a privileged attacker.

Concurrency (ASES-B1-WU-C, Evidence Concurrency Hardening): `persist_json`'s
critical section -- decide whether to write to the intended path or a
digest-disambiguated alternate, then write the record and its `.sha256`
sidecar -- is now:

- Serialized per intended target path via an exclusive lock
  (`_exclusive_lock`), implemented with atomic `os.open(..., O_CREAT|O_EXCL)`
  file creation rather than `fcntl.flock`/`msvcrt.locking`. CPython implements
  `O_CREAT|O_EXCL` atomically on both POSIX (open(2)) and Windows (CreateFileW
  with CREATE_NEW), which avoids the flock-vs-Windows semantic divergence this
  repository had previously disclosed as an accepted limitation.
- Made atomic via `_atomic_write_bytes`: each file (the record and its
  `.sha256` sidecar) is written to a unique temporary name in the same
  directory, flushed and `fsync`-ed, then moved into place with `os.replace`,
  which is atomic on both POSIX and Windows (unlike `os.rename`, which fails
  on Windows if the destination already exists).

Known limitation (disclosed, not resolved here): if a writer crashes while
holding the lock, the `.lock` file is left behind with no automatic recovery
(no heartbeat/lease). A future writer for the same target will time out after
`lock_timeout` seconds and raise `EvidenceLockTimeout`; clearing a confirmed
stale lock after a crash is an operator action, not automated by this module.
This is consistent with WU-C's explicitly approved scope (no general
self-healing, no database migration).

Everything else -- the return contract (`persist_json` still returns the
stable file path string), the on-disk JSON format (`indent=2, sort_keys=True`),
the `.sha256` sidecar format, the digest-disambiguation behavior for
differing content under the same name, and `load_json` -- is unchanged from
the pre-WU-C implementation.
"""
import contextlib
import hashlib
import json
import os
import time
import uuid

EVIDENCE_DIR_ENV = "ASES_EVIDENCE_DIR"
_DEFAULT_LOCK_TIMEOUT_SECONDS = 10.0
_LOCK_POLL_INTERVAL_SECONDS = 0.02


class EvidenceLockTimeout(OSError):
    """Raised when an exclusive evidence lock cannot be acquired before the timeout."""


def default_evidence_dir():
    env = os.environ.get(EVIDENCE_DIR_ENV)
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".ases", "evidence")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _safe_name(text):
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in text)


@contextlib.contextmanager
def _exclusive_lock(lock_path, timeout=None):
    """Cross-platform mutual exclusion via atomic O_CREAT|O_EXCL file creation.

    See module docstring for why this was chosen over fcntl.flock/msvcrt.locking.
    """
    timeout = _DEFAULT_LOCK_TIMEOUT_SECONDS if timeout is None else timeout
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise EvidenceLockTimeout("timed out waiting for evidence lock: %s" % lock_path)
            time.sleep(_LOCK_POLL_INTERVAL_SECONDS)
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        yield
    finally:
        try:
            os.remove(lock_path)
        except OSError:
            pass


def _atomic_write_bytes(path, data):
    """Write `data` to `path` atomically: unique temp file + fsync + os.replace.

    os.replace is specified as atomic on both POSIX and Windows (unlike
    os.rename, which fails on Windows if the destination exists).
    """
    directory = os.path.dirname(path) or "."
    tmp_path = os.path.join(directory, ".tmp-%s-%s" % (os.getpid(), uuid.uuid4().hex))
    fd = os.open(tmp_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def persist_json(record, evidence_dir=None, kind="evidence", name=None, lock_timeout=None):
    """Persist a JSON record durably; returns the stable file path. Writes a .sha256 sidecar.

    `lock_timeout` (seconds, default 10.0) bounds how long this call waits for
    the exclusive lock on the intended target path before raising
    `EvidenceLockTimeout`.
    """
    evidence_dir = evidence_dir or default_evidence_dir()
    kind_dir = os.path.join(evidence_dir, kind)
    os.makedirs(kind_dir, exist_ok=True)

    if name is None:
        name = _safe_name(str(record.get("aggregate_id") or record.get("request_id") or "record"))
    else:
        name = _safe_name(name)

    payload = json.dumps(record, indent=2, sort_keys=True).encode("utf-8")
    digest = sha256_bytes(payload)
    base_path = os.path.join(kind_dir, name + ".json")
    lock_path = base_path + ".lock"

    with _exclusive_lock(lock_path, timeout=lock_timeout):
        path = base_path
        # never overwrite unrelated evidence with different content
        if os.path.exists(path):
            with open(path, "rb") as f:
                existing = sha256_bytes(f.read())
            if existing != digest:
                path = os.path.join(kind_dir, name + "-" + digest[:8] + ".json")

        _atomic_write_bytes(path, payload)
        _atomic_write_bytes(path + ".sha256", digest.encode("utf-8"))
    return path


def load_json(ref, validator=None):
    """Load + verify content hash (+ optional validate). Raises on missing/corrupt/invalid."""
    if not os.path.exists(ref):
        raise FileNotFoundError("evidence not found: %s" % ref)
    with open(ref, "rb") as f:
        data = f.read()
    sidecar = ref + ".sha256"
    if os.path.exists(sidecar):
        with open(sidecar, "r", encoding="utf-8") as f:
            expected = f.read().strip()
        actual = sha256_bytes(data)
        if expected != actual:
            raise ValueError("evidence hash mismatch (corrupted): %s" % ref)
    record = json.loads(data.decode("utf-8"))
    if validator is not None:
        validator(record)
    return record

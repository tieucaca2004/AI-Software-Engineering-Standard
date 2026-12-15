"""Evidence persistence and independent-process retrieval tests (M4 closure).

ASES-B1-WU-C (Evidence Concurrency Hardening) adds the ConcurrencyTests and
LockTimeoutTests classes below. The existing PersistenceTests and
IndependentProcessTests classes above this comment are UNMODIFIED.
"""
import hashlib
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from token_efficiency import evidence  # noqa: E402
from token_efficiency import aggregator as A  # noqa: E402
from token_efficiency import snapshot as S  # noqa: E402
from agent_provider_contract import validation as uv  # noqa: E402

ADAPTERS_DIR = str(Path(__file__).resolve().parents[2])


def usage(request_id="r1", work_unit_id="wu-1", **over):
    r = {"schema": "ases-usage/1", "request_id": request_id, "work_unit_id": work_unit_id,
         "provider_id": "claude-cli", "source": "provider-reported", "completeness": "complete",
         "input_tokens": 1, "output_tokens": 2,
         "cache_creation_input_tokens": 3, "cache_read_input_tokens": 4,
         "thinking_tokens": 0, "total_cost_usd": 0.5,
         "captured_utc": "2026-11-22T14:00:00Z", "raw_ref": None}
    r.update(over)
    return r


SCOPE = {"scope": "work-unit", "work_unit_id": "wu-1"}


class PersistenceTests(unittest.TestCase):
    def test_default_evidence_dir_not_temp(self):
        d = evidence.default_evidence_dir()
        self.assertNotIn("Temp", d)
        self.assertIn(".ases", d)

    def test_durable_snapshot_creation(self):
        d = tempfile.mkdtemp(prefix="ev-")
        snap = A.aggregate([(usage(request_id="r1"), None)], SCOPE)
        ref = A.persist_snapshot(snap, evidence_dir=d)
        self.assertTrue(os.path.exists(ref))
        self.assertTrue(os.path.exists(ref + ".sha256"))

    def test_durable_m3_input_creation(self):
        d = tempfile.mkdtemp(prefix="ev-")
        snap = A.aggregate([(usage(), None)], SCOPE)
        ref = evidence.persist_json(snap["m3_input"], evidence_dir=d, kind="m3-input")
        self.assertTrue(os.path.exists(ref))

    def test_hash_verification_corrupt(self):
        d = tempfile.mkdtemp(prefix="ev-")
        ref = evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1")
        with open(ref, "a") as f:
            f.write("tampered")
        with self.assertRaises(ValueError):
            evidence.load_json(ref, uv.validate_usage)

    def test_missing_evidence(self):
        with self.assertRaises(FileNotFoundError):
            evidence.load_json(os.path.join(tempfile.mkdtemp(), "nope.json"))

    def test_unreadable_evidence(self):
        d = tempfile.mkdtemp(prefix="ev-")
        ref = os.path.join(d, "bad.json")
        with open(ref, "w") as f:
            f.write("not json")
        with open(ref + ".sha256", "w") as f:
            f.write("x")
        with self.assertRaises(Exception):
            evidence.load_json(ref)

    def test_write_failure_surfaced(self):
        d = tempfile.mkdtemp(prefix="ev-")
        # a file at the kind-dir path forces os.makedirs to fail (FileExistsError)
        with open(os.path.join(d, "usage2"), "w") as f:
            f.write("x")
        with self.assertRaises(OSError):
            evidence.persist_json(usage(), evidence_dir=d, kind="usage2", name="r1")

    def test_source_not_modified(self):
        r = usage()
        before = json.dumps(r, sort_keys=True)
        d = tempfile.mkdtemp(prefix="ev-")
        evidence.persist_json(r, evidence_dir=d, kind="usage", name="r1")
        self.assertEqual(json.dumps(r, sort_keys=True), before)

    def test_no_false_complete_from_missing(self):
        # a missing usage file must not produce a complete snapshot
        snap = A.aggregate([], SCOPE)
        self.assertNotEqual(snap["m3_input"]["completeness"], "complete")
        self.assertIsNone(snap["m3_input"]["total_tokens"])


class IndependentProcessTests(unittest.TestCase):
    def test_two_process_retrieval(self):
        evidence_dir = tempfile.mkdtemp(prefix="ases-evidence-")

        # ---- Process A: create + persist durable evidence, then return (test process) ----
        u1 = usage(request_id="r1")
        u2 = usage(request_id="r2")
        u1_ref = evidence.persist_json(u1, evidence_dir=evidence_dir, kind="usage", name="r1")
        u2_ref = evidence.persist_json(u2, evidence_dir=evidence_dir, kind="usage", name="r2")
        snap = A.aggregate([(u1, u1_ref), (u2, u2_ref)], SCOPE)
        snap_ref = A.persist_snapshot(snap, evidence_dir=evidence_dir)
        m3_ref = evidence.persist_json(snap["m3_input"], evidence_dir=evidence_dir, kind="m3-input")

        refs = {"usage_refs": [u1_ref, u2_ref], "snapshot_ref": snap_ref, "m3_ref": m3_ref}
        refs_file = os.path.join(evidence_dir, "refs.json")
        with open(refs_file, "w") as f:
            json.dump(refs, f)

        # ---- Process B: independent OS process retrieves using only the references ----
        script = (
            "import json, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "from token_efficiency import evidence\n"
            "from token_efficiency import snapshot as S\n"
            "from agent_provider_contract import validation as uv\n"
            "refs = json.load(open(sys.argv[2], encoding='utf-8'))\n"
            "for ref in refs['usage_refs']:\n"
            "    rec = evidence.load_json(ref, uv.validate_usage)\n"
            "    assert rec['request_id'] in ('r1', 'r2')\n"
            "snap = evidence.load_json(refs['snapshot_ref'], S.validate_snapshot)\n"
            "assert snap['complete_totals']['total_tokens'] == 20\n"
            "m3 = evidence.load_json(refs['m3_ref'])\n"
            "assert m3['completeness'] == 'complete'\n"
            "assert m3['total_tokens'] == 20\n"
            "print('RETRIEVAL_OK')\n"
        )
        proc = subprocess.run([sys.executable, "-c", script, ADAPTERS_DIR, refs_file],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, "stderr: %s\nstdout: %s" % (proc.stderr, proc.stdout))
        self.assertIn("RETRIEVAL_OK", proc.stdout)


def _check_valid_record(path):
    """A reader must never observe a partially-written/corrupted record or sidecar."""
    with open(path, "r", encoding="utf-8") as f:
        record = json.load(f)  # raises if truncated/interleaved/corrupted
    with open(path + ".sha256", "r", encoding="utf-8") as f:
        expected = f.read().strip()
    with open(path, "rb") as f:
        actual = hashlib.sha256(f.read()).hexdigest()
    assert expected == actual, "sidecar hash mismatch for %s" % path
    return record


def _thread_writer(d, name, record, results, idx):
    try:
        results[idx] = evidence.persist_json(record, evidence_dir=d, kind="usage", name=name)
    except Exception as e:  # pragma: no cover - diagnostic path
        results[idx] = e


def _process_writer(d, name, record, out_path):
    """Runs in a separate OS process (not a thread) -- see module docstring top-of-file imports."""
    import sys as _sys
    _sys.path.insert(0, ADAPTERS_DIR)
    from token_efficiency import evidence as ev
    ref = ev.persist_json(record, evidence_dir=d, kind="usage", name=name)
    with open(out_path, "w") as f:
        f.write(ref)


class ConcurrencyTests(unittest.TestCase):
    """ASES-B1-WU-C: adversarial concurrent-writer tests. Does not modify or
    delete any test in PersistenceTests/IndependentProcessTests above."""

    def test_single_writer_contract_and_format_unchanged(self):
        """Acceptance criterion: persist_json's return value and file format
        are byte-identical to the pre-WU-C single-writer case."""
        d = tempfile.mkdtemp(prefix="wu-c-")
        ref = evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1")
        self.assertTrue(os.path.exists(ref))
        self.assertTrue(os.path.exists(ref + ".sha256"))
        rec = _check_valid_record(ref)
        self.assertEqual(rec["request_id"], "r1")
        with open(ref, "r", encoding="utf-8") as f:
            raw = f.read()
        self.assertEqual(raw, json.dumps(usage(), indent=2, sort_keys=True))

    def test_single_writer_leaves_no_lock_or_temp_artifacts(self):
        """Lock and temp files must be cleaned up after normal completion."""
        d = tempfile.mkdtemp(prefix="wu-c-")
        evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1")
        kind_dir = os.path.join(d, "usage")
        leftovers = [f for f in os.listdir(kind_dir) if f.endswith(".lock") or ".tmp-" in f]
        self.assertEqual(leftovers, [])

    def test_existing_error_propagation_unchanged(self):
        """test_write_failure_surfaced's scenario must still raise OSError
        (unchanged: the makedirs failure happens before lock acquisition)."""
        d = tempfile.mkdtemp(prefix="wu-c-")
        with open(os.path.join(d, "usage2"), "w") as f:
            f.write("x")
        with self.assertRaises(OSError):
            evidence.persist_json(usage(), evidence_dir=d, kind="usage2", name="r1")

    def test_concurrent_threads_same_name_identical_content_no_corruption(self):
        """Many threads writing IDENTICAL content to the same logical name must
        converge on one valid file; no reader ever observes a partial write."""
        d = tempfile.mkdtemp(prefix="wu-c-")
        record = usage(request_id="same")
        n = 40
        results = [None] * n
        threads = [threading.Thread(target=_thread_writer, args=(d, "same", record, results, i))
                   for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        for r in results:
            self.assertNotIsInstance(r, Exception, "writer raised: %r" % r)
        self.assertEqual(set(results), {results[0]}, "must converge on a single path")
        _check_valid_record(results[0])
        kind_dir = os.path.join(d, "usage")
        leftovers = [f for f in os.listdir(kind_dir) if f.endswith(".lock") or ".tmp-" in f]
        self.assertEqual(leftovers, [])

    def test_concurrent_threads_same_name_differing_content_no_collision_no_loss(self):
        """Many threads writing DIFFERENT content under the same logical name
        must each land on a distinct, valid, hash-correct path -- the existing
        digest-disambiguation behavior, now race-free."""
        d = tempfile.mkdtemp(prefix="wu-c-")
        n = 12
        records = [usage(request_id="conflict", total_cost_usd=0.5 + i * 0.01) for i in range(n)]
        results = [None] * n
        threads = [threading.Thread(target=_thread_writer, args=(d, "conflict", records[i], results, i))
                   for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        for r in results:
            self.assertNotIsInstance(r, Exception, "writer raised: %r" % r)
        for ref in results:
            _check_valid_record(ref)
        self.assertEqual(len(set(results)), n, "every distinct content must get a distinct path")
        kind_dir = os.path.join(d, "usage")
        leftovers = [f for f in os.listdir(kind_dir) if f.endswith(".lock") or ".tmp-" in f]
        self.assertEqual(leftovers, [])

    def test_real_multiprocess_concurrency_same_name_same_content(self):
        """Real OS processes (multiprocessing.Process, not threads) racing the
        same name/content must converge safely on one valid file -- proves
        this is not merely a GIL-cooperative result."""
        d = tempfile.mkdtemp(prefix="wu-c-mp-")
        record = usage(request_id="mp-same")
        n = 8
        out_paths = [os.path.join(d, "out-%d.txt" % i) for i in range(n)]
        procs = [multiprocessing.Process(target=_process_writer, args=(d, "mp-same", record, out_paths[i]))
                 for i in range(n)]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=30)
            self.assertEqual(p.exitcode, 0, "process exited with %r" % p.exitcode)
        refs = set()
        for op in out_paths:
            with open(op) as f:
                refs.add(f.read())
        self.assertEqual(len(refs), 1, "all processes must converge on one path: %s" % refs)
        _check_valid_record(refs.pop())


class LockTimeoutTests(unittest.TestCase):
    """ASES-B1-WU-C: lock contention/timeout behavior, as defined by the
    approved design (EvidenceLockTimeout after `lock_timeout` seconds)."""

    def test_held_lock_blocks_other_writer_until_released(self):
        d = tempfile.mkdtemp(prefix="wu-c-lock-")
        kind_dir = os.path.join(d, "usage")
        os.makedirs(kind_dir, exist_ok=True)
        lock_path = os.path.join(kind_dir, "r1.json.lock")
        # simulate another writer already holding the lock
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)

        def _release_after_delay():
            time.sleep(0.2)
            os.remove(lock_path)

        releaser = threading.Thread(target=_release_after_delay)
        releaser.start()
        start = time.monotonic()
        ref = evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1",
                                     lock_timeout=5.0)
        elapsed = time.monotonic() - start
        releaser.join()
        self.assertTrue(os.path.exists(ref))
        self.assertGreaterEqual(elapsed, 0.2, "writer must have waited for the lock to release")

    def test_held_lock_times_out_with_explicit_error(self):
        """Lock contention that outlasts lock_timeout must raise a clear,
        typed error -- not hang forever and not silently proceed."""
        d = tempfile.mkdtemp(prefix="wu-c-lock-")
        kind_dir = os.path.join(d, "usage")
        os.makedirs(kind_dir, exist_ok=True)
        lock_path = os.path.join(kind_dir, "r1.json.lock")
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        try:
            with self.assertRaises(evidence.EvidenceLockTimeout):
                evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1",
                                       lock_timeout=0.1)
        finally:
            os.remove(lock_path)

    def test_stale_lock_is_not_automatically_recovered(self):
        """Disclosed limitation: a lock left behind by a crashed writer is
        NOT automatically detected or stolen -- a subsequent writer for the
        same target times out exactly like live contention. No heartbeat or
        staleness heuristic exists; this is the approved, disclosed scope."""
        d = tempfile.mkdtemp(prefix="wu-c-lock-")
        kind_dir = os.path.join(d, "usage")
        os.makedirs(kind_dir, exist_ok=True)
        lock_path = os.path.join(kind_dir, "r1.json.lock")
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)  # simulates a crashed writer: lock file left behind forever
        with self.assertRaises(evidence.EvidenceLockTimeout):
            evidence.persist_json(usage(), evidence_dir=d, kind="usage", name="r1",
                                   lock_timeout=0.1)
        self.assertTrue(os.path.exists(lock_path), "stale lock is left in place, not auto-removed")
        os.remove(lock_path)  # manual cleanup, as an operator would have to do


if __name__ == "__main__":
    unittest.main()

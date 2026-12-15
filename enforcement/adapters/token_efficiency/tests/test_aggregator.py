"""Usage aggregation and conflict-handling tests."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from token_efficiency import aggregator as A  # noqa: E402
from token_efficiency import snapshot as S  # noqa: E402


def usage(request_id="r1", work_unit_id="wu-1", completeness="complete", **over):
    r = {"schema": "ases-usage/1", "request_id": request_id, "work_unit_id": work_unit_id,
         "provider_id": "claude-cli", "source": "provider-reported", "completeness": completeness,
         "input_tokens": 1, "output_tokens": 2,
         "cache_creation_input_tokens": 3, "cache_read_input_tokens": 4,
         "thinking_tokens": 0, "total_cost_usd": 0.5,
         "captured_utc": "2026-11-22T14:00:00Z", "raw_ref": None}
    r.update(over)
    return r


def recs(*items):
    """Convert a list of (record, ref) or record into (record, ref) pairs."""
    out = []
    for it in items:
        if isinstance(it, tuple):
            out.append(it)
        else:
            out.append((it, "ref-" + it.get("request_id", "x")))
    return out


SCOPE = {"scope": "work-unit", "work_unit_id": "wu-1"}


class DedupTests(unittest.TestCase):
    def test_identical_complete_dedup(self):
        snap = A.aggregate(recs(usage(), usage()), SCOPE)
        self.assertEqual(snap["complete_totals"]["request_count"], 1)
        self.assertEqual(snap["completeness_status"], "complete")

    def test_partial_then_complete_replacement(self):
        snap = A.aggregate(recs(usage(completeness="partial", output_tokens=None),
                                usage()), SCOPE)
        self.assertEqual(snap["complete_totals"]["request_count"], 1)
        self.assertEqual(snap["completeness_status"], "complete")
        self.assertEqual(snap["complete_totals"]["total_tokens"], 10)

    def test_same_request_once(self):
        snap = A.aggregate(recs(usage(), usage(), usage(completeness="partial", output_tokens=None)), SCOPE)
        self.assertEqual(snap["complete_totals"]["request_count"], 1)

    def test_different_requests_separate(self):
        snap = A.aggregate(recs(usage(request_id="r1"), usage(request_id="r2")), SCOPE)
        self.assertEqual(snap["complete_totals"]["request_count"], 2)
        self.assertEqual(snap["complete_totals"]["total_tokens"], 20)


class ConflictTests(unittest.TestCase):
    def test_conflicting_complete(self):
        snap = A.aggregate(recs(usage(input_tokens=1), usage(input_tokens=99)), SCOPE)
        self.assertEqual(snap["completeness_status"], "conflicted")
        self.assertEqual(len(snap["conflicts"]), 1)
        self.assertIn("input_tokens", snap["conflicts"][0]["differing_fields"])
        self.assertEqual(snap["complete_totals"]["request_count"], 0)  # excluded from primary

    def test_conflict_excluded_from_primary(self):
        snap = A.aggregate(recs(usage(request_id="r1", input_tokens=1),
                                usage(request_id="r1", input_tokens=2),
                                usage(request_id="r2")), SCOPE)
        self.assertEqual(snap["complete_totals"]["request_count"], 1)  # only r2 counted
        self.assertEqual(snap["complete_totals"]["total_tokens"], 10)

    def test_no_first_last_resolution(self):
        snap = A.aggregate(recs(usage(input_tokens=1), usage(input_tokens=2), usage(input_tokens=3)), SCOPE)
        self.assertEqual(snap["completeness_status"], "conflicted")
        self.assertEqual(len(snap["conflicts"]), 1)


class TotalsTests(unittest.TestCase):
    def test_token_formulas(self):
        # input=1, output=2, cache_create=3, cache_read=4 -> input total=8, output=2, total=10
        snap = A.aggregate(recs(usage()), SCOPE)
        ct = snap["complete_totals"]
        self.assertEqual(ct["total_input_tokens"], 8)
        self.assertEqual(ct["total_output_tokens"], 2)
        self.assertEqual(ct["total_tokens"], 10)

    def test_no_thinking_double_count(self):
        snap = A.aggregate(recs(usage(thinking_tokens=1000)), SCOPE)
        self.assertEqual(snap["complete_totals"]["total_tokens"], 10)  # thinking not added

    def test_no_cache_double_count(self):
        snap = A.aggregate(recs(usage(cache_creation_input_tokens=3, cache_read_input_tokens=4)), SCOPE)
        self.assertEqual(snap["complete_totals"]["total_input_tokens"], 8)  # 1+3+4, not doubled

    def test_cost_sum(self):
        snap = A.aggregate(recs(usage(request_id="r1", total_cost_usd=0.5),
                                usage(request_id="r2", total_cost_usd=0.25)), SCOPE)
        self.assertAlmostEqual(snap["complete_totals"]["total_cost_usd"], 0.75)

    def test_missing_cost_stays_null(self):
        snap = A.aggregate(recs(usage(total_cost_usd=None)), SCOPE)
        self.assertIsNone(snap["complete_totals"]["total_cost_usd"])


class BudgetSafetyTests(unittest.TestCase):
    def test_complete_scope_complete_m3_input(self):
        snap = A.aggregate(recs(usage()), SCOPE)
        self.assertEqual(snap["m3_input"]["completeness"], "complete")
        self.assertEqual(snap["m3_input"]["total_tokens"], 10)

    def test_partial_scope_not_complete(self):
        snap = A.aggregate(recs(usage(request_id="r1"),
                                usage(request_id="r2", completeness="partial", output_tokens=None)), SCOPE)
        self.assertNotEqual(snap["m3_input"]["completeness"], "complete")
        self.assertIsNone(snap["m3_input"]["total_tokens"])

    def test_conflicted_scope_not_complete(self):
        snap = A.aggregate(recs(usage(input_tokens=1), usage(input_tokens=2)), SCOPE)
        self.assertNotEqual(snap["m3_input"]["completeness"], "complete")
        self.assertIsNone(snap["m3_input"]["total_tokens"])

    def test_unavailable_scope(self):
        snap = A.aggregate(recs(usage(completeness="unavailable", source="unavailable",
                                      input_tokens=None, output_tokens=None,
                                      cache_creation_input_tokens=None, cache_read_input_tokens=None)), SCOPE)
        self.assertEqual(snap["completeness_status"], "partial")
        self.assertIsNone(snap["m3_input"]["total_tokens"])

    def test_empty_inventory(self):
        snap = A.aggregate([], SCOPE)
        self.assertEqual(snap["completeness_status"], "unavailable")
        self.assertIsNone(snap["m3_input"]["total_tokens"])


class EvidenceDeterminismTests(unittest.TestCase):
    def test_invalid_record_preserved(self):
        snap = A.aggregate(recs(usage(), {"schema": "ases-usage/1"}), SCOPE)
        self.assertEqual(len(snap["invalid_inputs"]), 1)

    def test_snapshot_validates(self):
        snap = A.aggregate(recs(usage()), SCOPE)
        S.validate_snapshot(snap)

    def test_deterministic_totals(self):
        a = A.aggregate(recs(usage(), usage(request_id="r2")), SCOPE)
        b = A.aggregate(recs(usage(), usage(request_id="r2")), SCOPE)
        self.assertEqual(a["complete_totals"], b["complete_totals"])

    def test_source_not_modified(self):
        r = usage()
        before = json.dumps(r, sort_keys=True)
        A.aggregate(recs(r), SCOPE)
        self.assertEqual(json.dumps(r, sort_keys=True), before)

    def test_persist_retrievable(self):
        snap = A.aggregate(recs(usage()), SCOPE)
        fd, path = tempfile.mkstemp(prefix="agg-", suffix=".json")
        os.close(fd)
        A.persist_snapshot(snap, path)
        with open(path) as f:
            loaded = json.load(f)
        self.assertEqual(loaded["complete_totals"]["total_tokens"], 10)
        os.remove(path)

    def test_m3_feed(self):
        from token_efficiency import evaluator as E
        snap = A.aggregate(recs(usage()), SCOPE)
        policy = {"schema": "ases-budget-policy/1", "policy_id": "p1", "policy_version": "1",
                  "scope": "work-unit", "metric": "tokens",
                  "warning_threshold": 100, "block_threshold": 1000}
        d = E.evaluate(policy, snap["m3_input"], policy_ref="p.json")
        self.assertEqual(d["decision"], "ALLOW")

    def test_cli_end_to_end(self):
        from token_efficiency import agg_cli
        d = tempfile.mkdtemp(prefix="m4-cli-")
        u1 = os.path.join(d, "u1.json")
        u2 = os.path.join(d, "u2.json")
        with open(u1, "w") as f:
            json.dump(usage(request_id="r1"), f)
        with open(u2, "w") as f:
            json.dump(usage(request_id="r2"), f)
        snap_path = os.path.join(d, "snapshot.json")
        m3_path = os.path.join(d, "m3.json")
        agg_cli.main(["--usage-files", u1, u2, "--scope", "work-unit", "--work-unit-id", "wu-1",
                      "--output", snap_path, "--m3-output", m3_path])
        with open(snap_path) as f:
            snap = json.load(f)
        S.validate_snapshot(snap)
        self.assertEqual(snap["complete_totals"]["total_tokens"], 20)
        with open(m3_path) as f:
            m3 = json.load(f)
        self.assertEqual(m3["completeness"], "complete")


class CorrelationEnvelopeTests(unittest.TestCase):
    """ASES-B1-WU-D: correlation is additive, carried but never interpreted
    by usage_signature/resolve_request (and, by construction, evaluate)."""

    def test_usage_signature_unaffected_by_correlation(self):
        base = A.usage_signature(usage())
        with_corr = A.usage_signature(usage(correlation={"project_id": "proj-ases",
                                                           "orchestration_id": "orch-9f2",
                                                           "execution_id": "exec-55",
                                                           "session_id": "sess-abc"}))
        self.assertEqual(base, with_corr)

    def test_usage_signature_unaffected_by_differing_correlation_values(self):
        """Two records differing ONLY in correlation values must still produce
        the identical signature -- correlation carries no identity weight."""
        sig_a = A.usage_signature(usage(correlation={"project_id": "proj-a"}))
        sig_b = A.usage_signature(usage(correlation={"project_id": "proj-b", "session_id": "sess-z"}))
        self.assertEqual(sig_a, sig_b)

    def test_resolve_request_identical_with_or_without_correlation(self):
        without = [usage(), usage()]
        with_corr = [usage(correlation={"project_id": "proj-ases"}),
                     usage(correlation={"project_id": "proj-ases", "session_id": "sess-abc"})]
        status_a, rec_a, conflicts_a = A.resolve_request(without)
        status_b, rec_b, conflicts_b = A.resolve_request(with_corr)
        self.assertEqual(status_a, status_b)
        self.assertEqual(conflicts_a, conflicts_b)
        self.assertEqual(status_a, "complete")

    def test_resolve_request_does_not_create_false_conflict_from_correlation(self):
        """Records with identical usage values but DIFFERING correlation must
        still dedup to 'complete', never spuriously 'conflicted'."""
        status, rec, conflicts = A.resolve_request([
            usage(correlation={"project_id": "proj-a", "session_id": "sess-1"}),
            usage(correlation={"project_id": "proj-b", "session_id": "sess-2"}),
        ])
        self.assertEqual(status, "complete")
        self.assertEqual(conflicts, [])

    def test_aggregate_identical_decision_with_or_without_correlation(self):
        """Full aggregate() pipeline: a record set with correlation present
        must produce an identical snapshot (aside from aggregate_id/
        generated_utc) and an identical downstream evaluate() decision,
        compared to the equivalent record set without correlation."""
        from token_efficiency import evaluator as E
        policy = {"schema": "ases-budget-policy/1", "policy_id": "p1", "policy_version": "1",
                  "scope": "work-unit", "metric": "tokens",
                  "warning_threshold": 100, "block_threshold": 1000}

        snap_without = A.aggregate(recs(usage(request_id="r1"), usage(request_id="r2")), SCOPE)
        snap_with = A.aggregate(recs(
            usage(request_id="r1", correlation={"project_id": "proj-ases", "orchestration_id": "orch-1"}),
            usage(request_id="r2", correlation={"project_id": "proj-ases", "orchestration_id": "orch-2"}),
        ), SCOPE)

        for key in ("complete_totals", "completeness_status", "conflicts", "invalid_inputs", "m3_input"):
            self.assertEqual(snap_without[key], snap_with[key],
                             "snapshot field %r must be identical regardless of correlation" % key)

        d_without = E.evaluate(policy, snap_without["m3_input"], policy_ref="p.json")
        d_with = E.evaluate(policy, snap_with["m3_input"], policy_ref="p.json")
        for key in ("decision", "reason", "measured_value", "admits_next"):
            self.assertEqual(d_without[key], d_with[key],
                             "decision field %r must be identical regardless of correlation" % key)

    def test_correlation_absent_byte_identical_to_pre_wu_d_behavior(self):
        """A record with correlation entirely absent must behave exactly as
        before -- this is a regression guard, not a new behavior."""
        snap = A.aggregate(recs(usage()), SCOPE)
        self.assertEqual(snap["complete_totals"]["total_tokens"], 10)
        self.assertEqual(snap["completeness_status"], "complete")
        self.assertNotIn("correlation", snap["m3_input"])


if __name__ == "__main__":
    unittest.main()

"""Tests for ases-usage/1 validation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agent_provider_contract import validation as v  # noqa: E402


def usage(**over):
    r = {
        "schema": v.USAGE_SCHEMA, "request_id": "r1", "work_unit_id": "wu-1", "provider_id": "claude-cli",
        "source": "provider-reported", "completeness": "complete",
        "input_tokens": 2, "output_tokens": 4,
        "cache_creation_input_tokens": 19297, "cache_read_input_tokens": 14517,
        "thinking_tokens": None, "total_cost_usd": None,
        "captured_utc": "2026-11-22T14:00:00Z", "raw_ref": None,
    }
    r.update(over)
    return r


class UsageValidationTests(unittest.TestCase):
    def test_complete_core_present_optional_null(self):
        v.validate_usage(usage())

    def test_complete_optional_zero(self):
        v.validate_usage(usage(thinking_tokens=0, total_cost_usd=0.0786837))

    def test_complete_core_null_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(cache_read_input_tokens=None))

    def test_partial_at_least_one_core(self):
        v.validate_usage(usage(completeness="partial", output_tokens=None,
                               cache_creation_input_tokens=None, cache_read_input_tokens=None))

    def test_partial_all_core_null_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(completeness="partial", input_tokens=None, output_tokens=None,
                                   cache_creation_input_tokens=None, cache_read_input_tokens=None))

    def test_unavailable(self):
        v.validate_usage(usage(source="unavailable", completeness="unavailable",
                               input_tokens=None, output_tokens=None,
                               cache_creation_input_tokens=None, cache_read_input_tokens=None))

    def test_unavailable_with_core_present_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(source="unavailable", completeness="unavailable"))

    def test_source_unavailable_requires_unavailable_completeness(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(source="unavailable", completeness="complete"))

    def test_complete_source_unavailable_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(source="unavailable"))

    def test_negative_tokens_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(input_tokens=-1))

    def test_non_integer_tokens_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(input_tokens=2.5))

    def test_string_tokens_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(input_tokens="2"))

    def test_bool_tokens_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(input_tokens=True))

    def test_missing_required_field(self):
        r = usage(); del r["work_unit_id"]
        with self.assertRaises(v.ValidationError):
            v.validate_usage(r)

    def test_invalid_source(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(source="verified"))

    def test_negative_cost_rejected(self):
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(total_cost_usd=-0.1))

    def test_deterministic_same_input_same_result(self):
        self.assertEqual(v.validate_usage(usage()), v.validate_usage(usage()))

    # --- ASES-B1-WU-D: correlation is additive and ignored by validate_usage ---

    def test_correlation_present_is_accepted(self):
        """validate_usage must accept a record with the optional correlation
        object present -- additionalProperties:true, no reject-unknown-key
        check for ases-usage/1."""
        rec = usage(correlation={"project_id": "proj-ases", "orchestration_id": "orch-9f2",
                                  "execution_id": "exec-55", "session_id": "sess-abc"})
        v.validate_usage(rec)  # must not raise

    def test_correlation_partial_object_is_accepted(self):
        """Every correlation sub-field is itself optional."""
        v.validate_usage(usage(correlation={"project_id": "proj-ases"}))
        v.validate_usage(usage(correlation={}))

    def test_correlation_present_vs_absent_identical_validation_result(self):
        """A record with correlation present/absent must validate identically
        in every other respect (correlation is carried, never interpreted)."""
        without = usage()
        with_corr = usage(correlation={"project_id": "proj-ases"})
        v.validate_usage(without)
        v.validate_usage(with_corr)
        # every field other than 'correlation' is identical between the two
        stripped = dict(with_corr)
        stripped.pop("correlation")
        self.assertEqual(stripped, without)

    def test_correlation_does_not_relax_existing_rejections(self):
        """Presence of correlation must not mask an otherwise-invalid record."""
        with self.assertRaises(v.ValidationError):
            v.validate_usage(usage(input_tokens=-1,
                                   correlation={"project_id": "proj-ases"}))


if __name__ == "__main__":
    unittest.main()

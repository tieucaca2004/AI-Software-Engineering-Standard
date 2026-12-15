"""Tests for the ProviderAdapter structural contract (ases_b1_wu_b).

Proves:
- The existing, UNMODIFIED ClaudeCliAdapter structurally satisfies
  ProviderAdapter (no inheritance, no code change).
- ClaudeCliAdapter does NOT need (and does not satisfy) the optional
  ProviderAdapterWithRawEvidence extension -- confirming the optional method
  is never silently treated as required.
- An adapter missing a required method fails structural conformance (the
  check is a real verification, not a tautology).
- A fully conforming adapter that also implements capture_raw_evidence
  satisfies the extended Protocol too.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # agent_provider_contract dir
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # adapters dir
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "claude-cli"))  # claude-cli dir

from provider_adapter import ProviderAdapter, ProviderAdapterWithRawEvidence  # noqa: E402
import claude_adapter as claude_adapter_mod  # noqa: E402


class _CompleteFakeAdapter:
    """Implements exactly the four required ProviderAdapter methods."""

    def identity(self):
        return {"schema": "ases-provider/1", "provider_id": "fake", "provider_version": "0",
                "adapter_version": "0"}

    def is_available(self):
        return True

    def execute(self, request):
        return {"schema": "ases-exec-result/1"}

    def normalize_usage(self, request, provider_output, captured_utc=None, raw_ref=None):
        return None


class _CompleteFakeAdapterWithRawEvidence(_CompleteFakeAdapter):
    """Additionally implements the OPTIONAL capture_raw_evidence method."""

    def capture_raw_evidence(self, provider_output):
        return None


class _IncompleteFakeAdapter:
    """Deliberately missing `execute` and `normalize_usage`."""

    def identity(self):
        return {}

    def is_available(self):
        return True


class ProviderAdapterProtocolConformanceTests(unittest.TestCase):
    def test_complete_fake_adapter_satisfies_base_protocol(self):
        self.assertIsInstance(_CompleteFakeAdapter(), ProviderAdapter)

    def test_complete_fake_adapter_does_not_satisfy_extended_protocol(self):
        """A conforming adapter without capture_raw_evidence does NOT satisfy
        the extended Protocol -- the optional capability is genuinely optional,
        never silently required."""
        self.assertNotIsInstance(_CompleteFakeAdapter(), ProviderAdapterWithRawEvidence)

    def test_complete_fake_adapter_with_raw_evidence_satisfies_both(self):
        adapter = _CompleteFakeAdapterWithRawEvidence()
        self.assertIsInstance(adapter, ProviderAdapter)
        self.assertIsInstance(adapter, ProviderAdapterWithRawEvidence)

    def test_incomplete_adapter_fails_base_protocol_conformance(self):
        """A structurally incomplete class must NOT falsely pass -- proves the
        check is a real verification, not a tautology."""
        self.assertNotIsInstance(_IncompleteFakeAdapter(), ProviderAdapter)

    def test_plain_object_fails_base_protocol_conformance(self):
        self.assertNotIsInstance(object(), ProviderAdapter)


class ClaudeCliAdapterStructuralConformanceTests(unittest.TestCase):
    """Proves the real, UNMODIFIED ClaudeCliAdapter satisfies ProviderAdapter
    without inheriting from it and without any code change."""

    def test_claude_adapter_class_does_not_inherit_provider_adapter(self):
        """No inheritance was added to ClaudeCliAdapter to satisfy the
        Protocol -- structural typing alone is responsible for conformance."""
        self.assertNotIn(ProviderAdapter, claude_adapter_mod.ClaudeCliAdapter.__mro__)

    def test_claude_adapter_instance_satisfies_provider_adapter(self):
        adapter = claude_adapter_mod.ClaudeCliAdapter({})
        self.assertIsInstance(adapter, ProviderAdapter)

    def test_claude_adapter_does_not_satisfy_extended_raw_evidence_protocol(self):
        """ClaudeCliAdapter has no capture_raw_evidence method today; it must
        remain fully compatible with the base ProviderAdapter contract while
        correctly NOT satisfying the optional extension."""
        adapter = claude_adapter_mod.ClaudeCliAdapter({})
        self.assertFalse(hasattr(adapter, "capture_raw_evidence"))
        self.assertIsInstance(adapter, ProviderAdapter)
        self.assertNotIsInstance(adapter, ProviderAdapterWithRawEvidence)

    def test_claude_adapter_required_methods_present_and_callable(self):
        adapter = claude_adapter_mod.ClaudeCliAdapter({})
        for name in ("identity", "is_available", "execute", "normalize_usage"):
            self.assertTrue(callable(getattr(adapter, name, None)), "%s must be callable" % name)


if __name__ == "__main__":
    unittest.main()

"""ProviderAdapter structural contract (Protocol) — ASES Agent Provider Contract.

Defines the provider-neutral structural interface a provider adapter is expected
to satisfy. This module adds NO registry, NO dispatch logic, and NO base-class
requirement, and it does not change any existing adapter's behavior. It exists
purely as a typing/documentation contract that the existing `ClaudeCliAdapter`
(`enforcement/adapters/claude-cli/claude_adapter.py`) already satisfies today
without any code change (Python structural typing via `typing.Protocol`).

Ownership and scope (Founder decision FD-3 — APPROVED: Option C, Hybrid;
ASES-B1-WU-A, 2026-12-15; see
`docs/governance/work-units/ases-b1-wu01-multi-provider-architecture/
FOUNDER_DECISION_REGISTER.md`): ASES defines this interface and ships concrete
adapters; provider-selection/registry/dispatch ownership belongs to whichever
system is the verified execution-dispatch owner — not assumed here to be
Universal-Orchestrator. This module intentionally contains no registry, no
provider-selection logic, and no dispatch mechanism (ASES-B1-WU-B scope,
`docs/governance/work-units/ases-b1-wu01-multi-provider-architecture/
PROVIDER_ADAPTER_CONTRACT.md` §2, §9).

Required methods mirror `ClaudeCliAdapter`'s existing public surface exactly;
no new method is required of any existing adapter and no adapter needs to
inherit from this module's classes to satisfy them (`isinstance(x,
ProviderAdapter)` checks structural conformance only).
"""
from typing import Any, Optional, Protocol, runtime_checkable


@runtime_checkable
class ProviderAdapter(Protocol):
    """Provider-neutral structural contract every provider adapter satisfies.

    Preserves the existing, accepted contracts unchanged:
    - ``identity()`` returns an ``ases-provider/1`` record.
    - ``execute()`` returns an ``ases-exec-result/1`` record.
    - ``normalize_usage()`` returns an ``ases-usage/1`` record, or ``None`` when
      usage cannot be attributed/collected (never fabricated).
    """

    def identity(self) -> dict:
        """Return an ``ases-provider/1`` record describing this adapter/provider."""
        ...

    def is_available(self) -> bool:
        """Return whether the underlying provider/executable is currently usable."""
        ...

    def execute(self, request: dict) -> dict:
        """Execute an ``ases-exec-request/1`` and return an ``ases-exec-result/1`` record."""
        ...

    def normalize_usage(
        self,
        request: dict,
        provider_output: Any,
        captured_utc: Optional[str] = None,
        raw_ref: Optional[str] = None,
    ) -> Optional[dict]:
        """Normalize raw provider output into an ``ases-usage/1`` record, or ``None``.

        Must preserve the existing coerce-or-null discipline: a reported zero
        stays zero, a missing metric stays null, negative values are never
        silently clamped, and any returned record must still pass
        ``agent_provider_contract.validation.validate_usage``.
        """
        ...


@runtime_checkable
class ProviderAdapterWithRawEvidence(ProviderAdapter, Protocol):
    """Optional, additive extension of :class:`ProviderAdapter`.

    An adapter satisfies this extended Protocol only if it *also* implements
    ``capture_raw_evidence``. This is intentionally a **separate** Protocol,
    not a change to :class:`ProviderAdapter` itself: an adapter without this
    method (the existing ``ClaudeCliAdapter`` included) still fully satisfies
    :class:`ProviderAdapter` and is not required to satisfy this one. No
    runtime check anywhere in this module treats ``capture_raw_evidence`` as
    mandatory.
    """

    def capture_raw_evidence(self, provider_output: Any) -> Optional[str]:
        """Persist a raw, provider-specific usage-bearing payload and return an
        evidence ref distinct from the adapter's general ``output_ref``, or
        ``None`` if no such capture is available."""
        ...

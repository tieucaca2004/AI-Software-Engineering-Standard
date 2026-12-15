# PROVIDER ADAPTER CONTRACT — ASES-B1-WU01 (W1)

Mode: DESIGN ONLY — not implemented. See `MULTI_PROVIDER_ARCHITECTURE.md` §0 for
provenance and the prior external investigation this formalizes.

## 1. Current Shape (VERIFIED, re-confirmed this session)

`ClaudeCliAdapter` (`enforcement/adapters/claude-cli/claude_adapter.py`) already
exposes, informally, exactly the methods a formal interface needs:

| Method | Signature (current) | Returns | Status |
|---|---|---|---|
| `identity()` | `identity(self)` | `ases-provider/1` dict | EXISTING |
| `is_available()` | `is_available(self)` | bool | EXISTING |
| `build_command(request)` | Claude-CLI-specific; not part of a generic interface | `list[str]` | EXISTING, provider-specific |
| `execute(request)` | `execute(self, request)` | `ases-exec-result/1` dict | EXISTING |
| `normalize_usage(request, provider_output, captured_utc, raw_ref)` | `normalize_usage(self, request, provider_output, captured_utc=None, raw_ref=None)` | `ases-usage/1` dict or `None` | EXISTING |

There is **no** `ProviderAdapter` base class, ABC, or `Protocol` anywhere in this
repository today (confirmed by direct reads of `enforcement/adapters/**`); no
registry/dispatcher class exists either. Dispatch to "which adapter runs this
request" is entirely external to ASES today — no caller in this repository invokes
`ClaudeCliAdapter` except its own tests.

## 2. Proposed `ProviderAdapter` Interface (Class 0/1 — PROPOSED, not implemented)

```python
# PROPOSED — illustrative only
from typing import Protocol, Optional

class ProviderAdapter(Protocol):
    def identity(self) -> dict:
        """-> ases-provider/1 (schema UNCHANGED)."""
        ...

    def is_available(self) -> bool:
        ...

    def execute(self, request: dict) -> dict:
        """-> ases-exec-result/1 (schema UNCHANGED)."""
        ...

    def normalize_usage(self, request: dict, provider_output,
                         captured_utc: Optional[str] = None,
                         raw_ref: Optional[str] = None) -> Optional[dict]:
        """-> ases-usage/1 | None (schema UNCHANGED)."""
        ...

    # NEW, OPTIONAL — Class 1 additive; a default implementation may return None
    # (today's behavior, unchanged) for any adapter that does not implement it.
    def capture_raw_evidence(self, provider_output) -> Optional[str]:
        """Persist the provider's raw, unmodified usage-bearing payload and
        return an evidence ref distinct from the adapter's general output_ref."""
        ...
```

`ClaudeCliAdapter` satisfies this `Protocol` structurally, with **zero code
changes** (Python's structural typing requires no inheritance) — this keeps the
change Class 0 for the existing adapter and Class 1 for the interface's own
introduction.

## 3. Adapter Input / Output Contract (unchanged schemas)

| Direction | Schema | Owner | Notes |
|---|---|---|---|
| Input | `ases-exec-request/1` | Agent Provider Contract (`validation.py:48-73`) | `config.provider` is the only provider-selection field (free string); unknown `config` keys fail closed (`validation.py:65-68`) — a provider-specific config need must be a new named, validated field, not an unchecked bag |
| Output (execution) | `ases-exec-result/1` | Agent Provider Contract (`validation.py:76-162`) | Three independent axes: `status`, `output_state`, `evidence_state` — unchanged |
| Output (usage) | `ases-usage/1` | Agent Provider Contract (`validation.py:184-235`) | Four required core metrics + 2 optional metrics; `completeness` ∈ `{complete, partial, unavailable}` — unchanged |

## 4. Provider Identification and Model Identification

- **Provider identification**: `provider_id` (free string, e.g. `"claude-cli"`,
  proposed `"deepseek-api"`/`"openai-api"`). No enum restricts it today
  (`usage.json:13`); a provider is "known" only by which adapter is registered
  under that string, never by a schema-level allow-list.
- **Model identification**: not represented anywhere in `ases-usage/1` or
  `ases-provider/1` today — `provider_version` on `ases-provider/1`
  (`claude_adapter.py:52-58`) is the adapter/CLI version, not the model id used for
  a given request. **GAP**: no `model_id`/`model` field exists on the usage record
  itself. If model-level cost/reporting granularity is required (e.g. comparing
  `deepseek-chat` vs `deepseek-reasoner`), this is an additive field proposal for a
  future Work Unit, not resolved here, and is out of this mission's named FD list
  (flagged as **NEW-1** in `ARCHITECTURE_RISK_REGISTER.md`).

## 5. Usage Extraction, Normalization, Validation

```mermaid
sequenceDiagram
    participant UO as Caller (UO/DSH — dispatch)
    participant AD as ProviderAdapter (per-provider)
    participant PV as Provider (Claude CLI / DeepSeek / OpenAI)
    participant VAL as validation.validate_usage
    participant EV as evidence.persist_json

    UO->>AD: execute(ases-exec-request/1)
    AD->>PV: provider-specific invocation
    PV-->>AD: raw provider output (opaque to ASES)
    AD->>AD: normalize_usage(raw) -> ases-usage/1 | None
    Note over AD: coerce-or-null discipline — never fabricate a value<br/>(claude_adapter.py:130-141, _coerce_int/_coerce_number)
    AD->>VAL: validate_usage(record)
    VAL-->>AD: raises ValidationError, or OK
    AD->>EV: persist_usage(record) [if valid]
    EV-->>AD: evidence ref (stable path)
```

- **Extraction**: entirely per-adapter — each provider's raw JSON shape is
  provider-specific and must be hand-mapped onto the four core fields
  (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`,
  `cache_read_input_tokens`) plus the two optional fields
  (`thinking_tokens`, `total_cost_usd`).
- **Normalization rule (mandatory for every adapter, existing discipline)**:
  coerce-to-non-negative-int-or-null; **never fabricate a missing value**
  (`claude_adapter.py:130-141`). `0` is a reported value; `null` means not
  reported — this rule is schema-enforced (`validation.py:218-229`) and must be
  preserved by any new adapter.
- **Validation**: `validate_usage()` (`validation.py:184-235`) is the single
  provider-neutral gate every adapter's output must pass before being trusted. No
  adapter-specific validation bypass is proposed.

## 6. Error Handling and Unsupported Usage Fields

| Case | Rule (existing, must be preserved by every adapter) |
|---|---|
| Provider reports a field with no core-metric mapping (e.g. a provider-specific metadata blob) | Treated as informational; not core usage; never silently summed into the four core fields |
| Provider omits a core field | Record it as `null`, never `0`; `completeness` degrades to `partial`/`unavailable` accordingly (`validation.py:218-229`) |
| Provider returns a negative token/cost value | Rejected by `validate_usage` (`_is_nonneg_int`/`_is_nonneg_number`, `validation.py:176-181`) — the adapter must not pass it through; treat as `None` (unavailable), never clamp to 0 silently |
| Provider response is malformed/unparseable JSON | `_parse_json` returns `None` (`claude_adapter.py:112-120`); usage becomes `completeness=unavailable`, never fabricated |
| Adapter itself raises/crashes during normalization | Must not propagate into a false `ALLOW` — the execution's own `status`/`output_state`/`evidence_state` axes are independent of usage-collection failure (existing invariant, `README.md:19`) |
| Unknown/new provider id at ingestion | Accepted at schema level (free string); registry-level "unknown provider" handling is an ingestion-layer design item, not a schema one — see `ARCHITECTURE_RISK_REGISTER.md` R-9 |

## 7. Version Compatibility

- `ases-provider/1`'s `adapter_version` (separate from `provider_version`, the
  CLI/API's own version) already exists as the per-adapter version marker
  (`claude_adapter.py:22,56`). A new adapter bumps its own `adapter_version`; no
  schema-level adapter-version negotiation exists or is proposed.
- The four schemas (`ases-provider/1`, `ases-exec-request/1`, `ases-exec-result/1`,
  `ases-usage/1`) are not versioned beyond the literal `/1` suffix in their `schema`
  field. A future breaking change to any of them would require a new `/2` schema
  and an explicit migration plan — none is proposed in this mission.
- `additionalProperties: true` on `ases-usage/1` (`usage.json:8`) is the mechanism
  that lets the proposed `correlation` object (see `USAGE_DATA_FLOW.md`) and any
  future adapter-specific optional field be added without a schema version bump,
  as long as it is never required and never consulted by identity/dedup logic.

## 8. Adapter Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Constructed: ProviderAdapter(config)
    Constructed --> Discovered: is_available() checked by caller
    Discovered --> Unavailable: is_available() == False
    Discovered --> Ready: is_available() == True
    Ready --> Executing: execute(ases-exec-request/1)
    Executing --> ResultBuilt: provider responds / times out / is interrupted
    ResultBuilt --> UsageCollected: normalize_usage() called\n(independent of execution status — PROPOSED rule, already followed by claude_adapter.py)
    UsageCollected --> EvidencePersisted: persist_usage() via evidence.py
    EvidencePersisted --> [*]
    Unavailable --> [*]
```

No adapter lifecycle hooks beyond construction/availability/execute/normalize
exist or are proposed (no "warm up", "shut down", or "health check" beyond
`is_available()`); adding any would be new surface area not evidenced as needed by
the current single-adapter workload.

## 9. Adapter Registration and Discovery (PROPOSED — ownership is FD-3, **APPROVED:
Option C — Hybrid, WU-A, 2026-12-15**)

```python
# PROPOSED — illustrative only
AdapterRegistry = dict[str, ProviderAdapter]  # {provider_id: adapter instance}
```

A simple mapping, constructed by whichever layer currently decides which adapter to
invoke for a Work Unit. **FD-3 is now resolved as a Founder decision**: ASES
defines `ProviderAdapter` interfaces and concrete adapter contracts; registry
ownership belongs to the actual execution-dispatch owner, which must be
**verified before implementation** — it must **not** be assumed to be
Universal-Orchestrator without architectural evidence (Founder directive,
"ASES-B1-WU-A", FD-3). That verification has **not** been performed as of this
WU-A update; no registry has been implemented by either system.

## 10. Distinguishing the Five Concepts (per mission §5.W1)

| Concept | What it is | Where it would live | Current status |
|---|---|---|---|
| `ProviderAdapter` interface | The structural contract (Protocol) every adapter must satisfy | ASES (`agent_provider_contract` area, by analogy with the existing schemas) | PROPOSED |
| Provider-specific adapter | A concrete class implementing the interface for one provider (`ClaudeCliAdapter`, proposed `DeepSeekAdapter`) | ASES `enforcement/adapters/<provider>/` (existing convention) | 1 exists, N proposed |
| Adapter registry | The `{provider_id: adapter}` lookup/dispatch mechanism | **Ownership: APPROVED model is Hybrid (FD-3, WU-A) — ASES ships interface+adapters; registry lives with the verified execution-dispatch owner (not yet identified)** | Does not exist anywhere today |
| Usage normalizer | The per-adapter logic turning raw provider output into `ases-usage/1` | Inside each adapter (`normalize_usage`) — not a separate shared component, because every provider's raw shape differs | 1 exists (Claude CLI) |
| Usage validator | `validation.validate_usage` — the single, shared, provider-neutral gate | ASES (`agent_provider_contract/validation.py`) — already shared, already correct | EXISTING, unchanged |

## 11. Backward Compatibility for the Existing Claude CLI Adapter

`ClaudeCliAdapter` requires **zero code changes** to satisfy the proposed
`ProviderAdapter` Protocol (Python structural typing; Class 0). Its existing 26
tests (`enforcement/adapters/claude-cli/tests/`) continue to pass unmodified. No
method signature, return schema, or behavior changes for the existing adapter under
this proposal.

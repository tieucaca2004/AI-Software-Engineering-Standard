# USAGE DATA FLOW, IDENTITY AND AGGREGATION — ASES-B1-WU01 (W2, W3, W4)

Mode: DESIGN ONLY — not implemented. See `MULTI_PROVIDER_ARCHITECTURE.md` §0 for
provenance.

## 1. `ases-usage/1` Field Classification (W2)

Source: `enforcement/adapters/agent_provider_contract/schemas/usage.json`,
`validation.py:165-235`.

| Field | Required? | Provider-neutral or provider-specific | Notes |
|---|---|---|---|
| `schema` | Yes | Neutral | Literal `"ases-usage/1"` |
| `request_id` | Yes | Neutral | Identity-bearing (dedup key) |
| `work_unit_id` | Yes | Neutral | Identity-bearing (scope key) |
| `provider_id` | Yes | Neutral (free string) | Not an enum; any adapter may register a new value |
| `source` | Yes | Neutral | `provider-reported \| estimated \| unavailable` |
| `completeness` | Yes | Neutral | `complete \| partial \| unavailable` |
| `input_tokens` | Yes (nullable) | Neutral concept, provider-specific mapping | Every provider must map its own prompt/input token count here |
| `output_tokens` | Yes (nullable) | Neutral concept, provider-specific mapping | Maps to completion/output tokens |
| `cache_creation_input_tokens` | Yes (nullable) | Neutral concept, provider-specific mapping | Claude-specific field name; DeepSeek/OpenAI use different field names for a related concept (prompt cache hit/miss) — **mapping decision needed per adapter, not a schema change** |
| `cache_read_input_tokens` | Yes (nullable) | Same as above | Same mapping caveat |
| `thinking_tokens` | Optional | Neutral concept ("reasoning tokens if the provider reports them") | Maps to OpenAI's `completion_tokens_details.reasoning_tokens`/DeepSeek reasoner equivalents — **unverified without a real adapter** |
| `total_cost_usd` | Optional | Provider-specific computation, USD-only by field name | No currency field exists — see FD-7 |
| `captured_utc` | Yes | Neutral | ISO-8601 timestamp of capture, not of provider-side event time |
| `raw_ref` | Optional | Neutral | Currently holds the *adapter's general output ref*, not a provider-usage-specific raw capture (see `PROVIDER_ADAPTER_CONTRACT.md` §4, `capture_raw_evidence` proposal) |

### 1.1 Classification of Proposed Changes

| Change | Class | Rationale |
|---|---|---|
| Add optional `correlation` object | **Additive / Class 1** | `additionalProperties: true` already permits it (`usage.json:8`); absent field = today's exact behavior |
| Add optional `capture_raw_evidence()` adapter method | **Additive / Class 1** | No schema change; `raw_ref` keeps its existing type |
| Add `"project"`/`"provider"`/`"time-period"` as new `scope.scope` enum members | **Additive / Class 1** | Old `"work-unit"`/`"request"` members' behavior untouched |
| Add a currency field alongside `total_cost_usd` | **Additive / Class 1** | Only if implemented as a brand-new optional field, never a rename |
| Model-level identification field (`model_id`) | **Additive / Class 1** | Not currently requested by any FD; flagged as NEW-1 in the Risk Register |
| Rename/retype `total_cost_usd` | **Breaking / Class 3** | **NOT RECOMMENDED** — excluded from this design |
| Changing what counts as "the same request" for dedup (e.g. to support many executions per request_id) | **Breaking / Semantic / Class 4** | Directly alters `usage_signature`/`resolve_request`; requires a new, Founder-approved `algorithm_version` — see FD-5 |

No change in this document set is proposed as Breaking or Semantic-changing. Row 6
and row 7 above are named explicitly as **excluded from this report's
recommendations**.

## 2. Usage Data Flow Diagram

```mermaid
flowchart LR
    subgraph Provider_call["Per-provider adapter"]
        EXE["execute(request)"]
        NORM["normalize_usage(raw)"]
    end
    subgraph Contract_v["Agent Provider Contract"]
        VAL["validate_usage()"]
    end
    subgraph Evidence_v["Evidence layer"]
        PJ["evidence.persist_json()\n-> stable path + .sha256"]
    end
    subgraph Aggregation_v["Aggregation (M4)"]
        READ["read_usage_files() / (record, ref) pairs"]
        AGG2["aggregator.aggregate(records, scope)"]
    end
    subgraph Budget_v["Budget (M3)"]
        EVAL["evaluator.evaluate(policy, m3_input)"]
        DEC2["decision.py -> ases-budget-decision/1"]
    end

    EXE --> NORM --> VAL
    VAL -- "ases-usage/1 (valid)" --> PJ
    PJ -- "(record, ref)" --> READ --> AGG2
    AGG2 -- "ases-usage-aggregate/1\n(complete_totals, conflicts[], m3_input)" --> EVAL
    EVAL --> DEC2
    DEC2 -- "persisted via evidence.persist_json" --> PJ
```

Every hop above is already VERIFIED by `test_integration.py::EndToEndTests`
(usage → aggregate → evaluate → decision, M5) and re-confirmed this session (81
Token Efficiency tests, OK). No hop in this diagram is proposed to change.

## 3. Execution Identity and Correlation (W3)

### 3.1 Terminology (PROPOSED vocabulary, for Founder review)

| Concept | Definition | Current representative field |
|---|---|---|
| Record identity | What makes one `ases-usage/1` record the "same" reported usage as another | `request_id` (`aggregator.py:27-30`) |
| Execution identity | The single provider invocation that produced the record | Not modeled; `request_id` is implicitly overloaded to mean both the ASES-side request and the one provider call it caused |
| Correlation metadata | Identifiers letting a human/analytics system group records across systems, without affecting what the pipeline computes | PROPOSED `correlation.{project_id, orchestration_id, execution_id, session_id}` |
| Aggregation scope | The dimension the aggregator groups/sums over | `scope.scope ∈ {work-unit, request}` (`aggregator.py:41-51`) |

### 3.2 Correlation Envelope (PROPOSED, additive)

```json
{
  "schema": "ases-usage/1",
  "request_id": "r-123",
  "work_unit_id": "wu-1",
  "provider_id": "claude-cli",
  "...": "... all existing required fields unchanged ...",
  "correlation": {
    "project_id": "proj-ases",
    "orchestration_id": "orch-9f2",
    "execution_id": "exec-55",
    "session_id": "sess-abc"
  }
}
```

`correlation` is optional, carried but **never interpreted** by `validate_usage`,
`aggregator.resolve_request`, or `evaluator.evaluate` for identity/dedup/scope
decisions. A record with `correlation` absent behaves byte-identically to today.

### 3.3 Why "one request_id = one execution" must not be assumed

Mission requirement (§5.W3): never assume a 1:1 request_id-to-execution mapping.
Verified today: one `execute()` call produces at most one `ases-usage/1` record
(`claude_adapter.py:203-207`); the *missing* direction is a provider that
internally performs multiple calls under one externally-visible request (e.g. a
multi-turn agent session) — no field represents that today. `correlation.execution_id`
is the additive place to carry it, but **no new aggregation rule for "many
executions, one request" is proposed here** — this is FD-5, **APPROVED as Option
A (preserve current semantics), WU-A, 2026-12-15**: the status quo (a retry must
use a new `request_id`) is the Founder's recorded decision, not merely a
recommendation; option (b) remains foreclosed absent a dedicated, separate,
Class-4-labeled future authorization.

### 3.4 Correlation-Introduced Risks (why it is safe, and the one risk that remains)

- Cannot create a new false-dedup case: `correlation` is excluded from
  `usage_signature` (`aggregator.py:27-30` lists only `request_id, work_unit_id,
  provider_id` + the 4 core + 2 optional metrics).
- Cannot create a new false-conflict case, for the same reason.
- Cannot silently widen what counts as "the same request" — `request_id` remains
  the sole dedup key.
- **Residual risk**: if a future caller implements project-scoped aggregation keyed
  on `correlation.project_id`, that caller must independently re-derive/validate
  `project_id` against an authoritative record (the Work Unit's actual project
  assignment) — **never trust a self-reported correlation value for budget
  scoping.** This is the governance-integrity risk behind FD-4
  (**APPROVED as target architecture, Option B, WU-A — NOT ACTIVATED** until this
  safeguard exists), and is tracked as R-1 in `ARCHITECTURE_RISK_REGISTER.md`.

## 4. Aggregation and Deduplication (W4)

### 4.1 Current Mechanism (VERIFIED)

```mermaid
flowchart TD
    A["Group (record, ref) pairs by request_id"] --> B{"Any complete record\nin this group?"}
    B -- No --> C["status = best partial/unavailable\n(never a false complete)"]
    B -- Yes --> D{"All complete records\nshare the same usage_signature?"}
    D -- Yes --> E["status = complete\n(dedup to one record)"]
    D -- No --> F["status = conflicted\nquarantined into conflicts[]"]
    C --> G["completeness_status propagates conservatively\n(conflicted/partial/unavailable -> M3 input never 'complete')"]
    E --> G
    F --> G
    G --> H["m3_input: total_tokens/total_cost_usd set ONLY if completeness_status == 'complete'"]
```

- **Aggregation key**: `request_id` (grouping), `work_unit_id`/`request_id`
  (scope filter via `_in_scope`, `aggregator.py:55-58`).
- **Deduplication key**: identical `usage_signature` tuple
  (`request_id, work_unit_id, provider_id` + 4 core + 2 optional metrics,
  `aggregator.py:27-30`).
- **Conflict detection**: differing `usage_signature` among multiple `complete`
  records for the same `request_id` → `conflicted`, quarantined, never silently
  resolved by "pick one" (`aggregator.py:71-76`).
- **Token formula**: `total_input = input_tokens + cache_creation_input_tokens +
  cache_read_input_tokens`; `total_output = output_tokens`; `total_tokens =
  total_input + total_output`. `thinking_tokens` and cache breakdowns are not
  double-counted (`aggregator.py:79-87`).
- **Idempotency**: `aggregate()` is a pure function of its inputs
  (`aggregator.py:90-97`); re-running it over the same evidence files produces the
  same snapshot (modulo a fresh `aggregate_id`/`generated_utc`).
- **Atomicity / concurrent writers**: **GAP** — `evidence.persist_json` (used both
  by adapters writing usage records and by `persist_snapshot`/the decision CLI) has
  no file lock and no atomic rename; see §4.3.

### 4.2 Late-Arriving Usage and Re-Aggregation (FD-6)

No automatic re-aggregation/re-evaluation trigger exists for usage that arrives
after a Work Unit has already been evaluated (e.g. an async billing reconciliation
hours later). Today this is entirely operator-driven (re-run `agg_cli.py`/`cli.py`
manually). **FD-6 is now APPROVED (Option C, WU-A, 2026-12-15)**: automatic
detection/retry-of-reads/normalization-under-approved-rules/quarantine/logging/
alerting, with manual operator confirmation required before any re-evaluation that
could affect an existing ALLOW/WARN/BLOCK outcome — see
`FOUNDER_DECISION_REGISTER.md` FD-6 for the full bounded design. **Not yet
implemented.**

### 4.3 Concurrency and Evidence Persistence Design (also referenced from
`MULTI_PROVIDER_ARCHITECTURE.md` §4.4)

`evidence.persist_json` (`evidence.py:32-58`) does: `os.path.exists` check → read →
compare hash → write. This is a textbook TOCTOU race with no lock and no
atomic-rename — explicitly disclosed in this repository's own docs as an accepted
limitation ("no serialization/locking; sequential execution by discipline"), not a
newly-discovered defect.

```mermaid
flowchart LR
    W1["Writer A\n(adapter 1's usage record)"] -->|os.path.exists?| CHK["shared evidence path"]
    W2["Writer B\n(adapter 2's usage record, same name)"] -->|os.path.exists?| CHK
    CHK -->|both see 'not exists'| RACE["RACE: both proceed to write\n-> one write can be lost or\ninterleaved with the other"]
```

| Option | Mechanism | Verdict |
|---|---|---|
| A — File locking around `persist_json`'s critical section | Advisory lock (`flock`/Windows equivalent) per target file or per-kind directory | **Recommended**, stdlib-only, Class 1/2 |
| B — Atomic write (temp file + `os.replace`) | Write to a unique temp name, `fsync`, then atomic rename into place | **Recommended together with A** — solves the write-half of the race; A+B together solve both halves |
| C — Transactional storage (SQLite/WAL) | Replace file-per-record evidence with a DB table | Only justified once multi-dimension analytics volume demands `GROUP BY`-style queries — **not evidenced today** |
| D — Long-running ingestion service | A dedicated writer process over IPC/HTTP | **Not justified at current scale** — introduces a new runtime dependency and failure mode with no evidenced workload need |

**Recommendation: Option A+B.** Both are Class 1 (external contract unchanged:
`persist_json` still returns the same stable path; `load_json` behavior unchanged)
/ Class 2 (internal structural change) — no schema or evidence-shape change, no new
dependency (stdlib-only, matching the existing "stdlib-only, deterministic"
principle stated in `validation.py:1`).

## 5. Aggregation/Evidence Flow Diagram (target)

```mermaid
sequenceDiagram
    participant Adapter
    participant Ingest as Ingestion dispatcher (PROPOSED)
    participant Lock as File lock (PROPOSED, Option A)
    participant Evid as evidence.py (atomic write, PROPOSED Option B)
    participant Agg as aggregator.py (UNCHANGED)
    participant Eval as evaluator.py (UNCHANGED)

    Adapter->>Ingest: ases-usage/1 record + ref
    Ingest->>Ingest: validate_usage() [UNCHANGED call]
    Ingest->>Lock: acquire lock for target evidence path
    Lock-->>Ingest: granted
    Ingest->>Evid: write to temp name, fsync, os.replace
    Evid-->>Ingest: stable evidence path [UNCHANGED return contract]
    Ingest->>Lock: release
    Note over Agg: aggregator.aggregate() reads durable evidence files\n(dedup/conflict logic UNCHANGED)
    Agg->>Eval: m3_input (complete/partial/unavailable/conflicted)
    Eval-->>Eval: ALLOW/WARN/BLOCK/UNAVAILABLE [UNCHANGED contract]
```

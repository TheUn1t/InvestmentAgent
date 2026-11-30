# V1 audit remediation and acceptance

**Assessment: approved for offline V1 and for starting provider-adapter work against the bounded contract.** No unresolved Critical or High audit finding. A dataset still needs qualification before its observations are trusted. No live adapter, credentials, brokerage, LLM, database or trading capability was added. The original [independent audit](v1-audit.md) records the *before* state.

## Findings, causes, changes and disposition

| Audit finding | Root cause | Remediation and evidence |
|---|---|---|
| H1 High: sparse/ambiguous price series | Last date and count did not establish daily frequency, covered sessions or price basis. | Shared history/receipt checks guard market, security and correlations. Reject unsupported grid, currency, adjustment basis, gaps, malformed bars, stale/future history and insufficient core lookback. The monthly audit case now stops before any recommendation. XNYS calendar and synthetic sessions are distinct. |
| H2 High: synthetic-only contract | Both source and plan had a hard-coded/default true marker. | Required strict origin on sources and plan; snapshot/origin must agree for admitted evidence. Report and schema support both labels. CLI remains synthetic. The offline observed-contract test exercises a complete alternate response and rejects mixing. |
| H3 High: missing point-in-time coverage | An empty tuple stood for confirmed coverage; classification and derived metrics lacked source vintages. | New receipt status/coverage checks; observation, retrieval, effective and availability times; identity source; per-metric sources for observed inputs, including the components of historical/peer valuation. Reissued old conditions, later revisions, partial and stale empty caches cannot qualify. |
| H4 High: silently omitted cash | Portfolio input defaulted unknown cash to zero. | Cash is mandatory and passes the existing finite, exact-cent, USD-total validation. Explicit zero works; omission fails. |
| M1 Medium: fixture key collision | Normalizing dictionary keys silently replaced rows before uniqueness could be checked. | Validate normalized keys before insertion. Portfolio, universe and per-request returned ticker checks protect the other boundaries. |
| M2 Medium: exact drawdown underclassified | Subtracting one after binary division put an exact 8% decline just below the inclusive cutoff. | Decimal price-difference ratio; no change to risk thresholds or multipliers. Verified exact 8% path and representable neighbors of every volatility, drawdown and absolute-beta cutoff. Also covered portfolio concentration, trend, breadth, market volatility and tier boundaries. |
| M3 Medium: confidence depended on duplicate diagnostics | Each issue record cost points even for the same omission. | Preserve diagnostics; deduct once per `(field, kind)`. A duplicate stale coverage diagnostic costs 15, not 30. |
| M4 Medium: schema-valid history could be inconsistent | Deserialization trusted `validation.passed`. | Replay from the embedded snapshot before publication and on verified read. Refuse changed cash, incompatible code/format or inconsistent reconstruction. No authentication claim. |
| M5 Medium: provider failures could abort valid peers | No request completeness semantics or isolated parsing/retrieval failure boundary. | Market failure is fatal; per-symbol failure/invalid response is excluded and persisted. Mixed valid/bad candidates, all-ineligible cash, and replay after the source is unavailable are covered by local adapter tests. |
| L1 Low: installation/reproducibility | Wheel omitted defaults; code hash omitted runtime and fixture versions. | Package YAML, store runtime versions and content-derived fixture snapshot. Built a wheel offline using cached pinned setuptools and ran its extracted CLI. **Residual:** direct requirements are pinned, but no fully hash-locked transitive install. |
| L2 Low: scattered strategy policy | Not all model constants are YAML settings. | Treat code and config jointly as the strategy revision and require exact code for verified replay. **Retained design:** mathematical definitions, risk cutoffs and penalties remain versioned code, rather than newly exposing tunable strategy parameters in this remediation. |

## Changes by file

- New `src/data/quality.py` (calendar, source, coverage and daily admission) and `config/__init__.py` (packaged configuration).
- `src/models/{evidence,input,results}.py`, `src/data/{providers,synthetic}.py`: evidence, receipt, cash, identity, explicit origin and versioned record contracts; deterministic fixture adapter.
- `src/{market,indicators,fundamentals,events,scoring,pipeline}.py`, `src/portfolio/analysis.py`: evidence admission, factor lineage, exact boundaries, diagnostics, deterministic orchestration and guarded overlap. Allocation rules and numerical weights unchanged.
- `src/{persistence,reporting,main}.py`, `agent/output_schema.json`, `pyproject.toml`: replay verification, labels, output location, schema and packaging.
- New `tests/test_v1_remediation.py`; migrated setup in `tests/test_{allocation,market,models,portfolio,scoring,validation}.py` to provide explicit cash, provenance, receipts or valid sessions. Their original financial assertions were retained. `tests/test_v1_audit.py` was not edited.
- `README.md`, `docs/{architecture,data-model,implementation-decisions}.md` and this report. See [implementation decisions](implementation-decisions.md#audited-evidence-admission-v1-run-format-2) for the temporal, calendar, origin, failure and archive policies.

## Actual acceptance results

Windows, CPython 3.12.10. Before remediation: **72/72 original passed; 75 passed, 4 failed** with independent audit cases. After remediation:

| Execution | Result |
|---|---|
| `python -m pytest -v` | **114 passed in 3.18 s**: 72 original cases, all 7 unchanged audit cases, 35 new parametrized cases. No skips or expected failures. |
| `python -m src.main` | Exit 0; synthetic run `data/runs/4e66c9fa1f8040edbda534d4a0a92241.json`. As of 2026-12-01, seed 42: GOOGL $175.00, MSFT $130.77, NVDA $69.22; purchases **$374.99** + cash **$125.01** = **$500.00**. Minimum reserve $125.00; portfolio $10,000 → $10,500; existing VOO excess disclosed, no VOO purchase. |
| Full CLI with Python socket creation, connection helper and DNS resolver blocked *before application import* | Exit 0; run `908645f2b8fe40adb29b860a129c7f1b` in a temporary directory. Same purchases and cash; persisted file passed verified replay under the block. This was an application-process network block, not a machine-wide firewall test. |
| Historical compatibility | Read the new file with `read_verified_run`. The two original format-1 files were rejected by the format-2 reader; SHA-256 before and after CLI acceptance unchanged (`6ec8cb25…342bfc`, `7efc2e84…cc67f7`). Archived JSON remains available. |

New cases distinguish declared weekly/monthly frequency and physically missing daily bars, prefix truncation, duplicate/reversed/future bars, short/stale history, price/volume bounds, wrong snapshot, and failed parse/transport. Calendar cases include the 2025 mourning day, Good Friday and Thanksgiving's *open* Friday. Coverage tests distinguish all six statuses, stale receipts, missing current coverage and successful empty results. Portfolio and security thresholds use cent or adjacent floating-point neighbors; the original audit's independent financial oracles remain in place. The verified reader rejects an altered reconciled-run payload whose stored cash no longer agrees with its inputs.

## Limits of approval

The observed calendar covers **XNYS 2024–2026 only**. Unsupported dates, unscheduled symbol-specific halts and other exchanges need explicit support; no interpolated bars or inferred closures. Future adapters must attest the adjustment basis, instrument mapping, actual source vintage, and complete request coverage; a typed model cannot prove a vendor told the truth. Only data captured by the inclusive UTC cutoff is eligible. Format-1 records cannot be promoted by guessing these fields. No guarantees of archive authenticity, crash-proof directory durability, effective ETF look-through or strategy performance are implied. These limits do not prevent offline acceptance or contract-based adapter development.

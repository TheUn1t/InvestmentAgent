# V1 Final Release Acceptance Review

## Executive summary

The remediation is substantial and addresses the root causes identified by the
independent audit. Static review found explicit origin and point-in-time
provenance, retrieval completeness receipts, bounded daily-session admission,
mandatory portfolio cash, collision rejection, exact risk boundaries, isolated
candidate failures, evidence-backed allocation checks, and deterministic
captured-input replay.

The XNYS calendar is deliberately limited to 2024–2026. This is acceptable as
an explicit V1 boundary: unsupported dates and exchanges fail closed, rather
than being inferred. It is not acceptable for a production adapter to silently
extend the calendar. Calendar extension and qualification belong in the V2
provider foundation.

The dependency-management gap identified during manual Windows validation was
corrected. A clean virtual environment installed the project and development
dependencies successfully, and the required validation commands now pass.

## Original audit finding disposition

| Finding | Disposition | Independent review result |
|---|---|---|
| H1 price semantics and sampling | Remediated | `PriceHistory` declares interval, calendar, currency, and basis. Shared checks reject non-daily, sparse, stale, future, duplicate, reversed, and missing-session histories; receipts must cover the requested interval. The XNYS range is bounded and fails closed. |
| H2 observed data cannot be represented honestly | Remediated | `Provenance.synthetic` and `InvestmentPlan.synthetic` are required strict booleans. The run origin and snapshot are checked across market and candidate evidence; observed runs do not receive a synthetic seed. |
| H3 point-in-time coverage | Remediated | Provenance carries observation, effective, retrieval, availability, quality, source, provider, and snapshot fields. Identity and metric sources are represented, and receipts distinguish complete, empty, partial, stale, failed, and unavailable responses. |
| H4 omitted portfolio cash | Remediated | `PortfolioInput.cash` has no default. Explicit zero remains valid and is retained through the run. |
| M1 normalized security collision | Remediated | Normalized ticker uniqueness is checked before fixture insertion and at portfolio/configuration boundaries. |
| M2 risk boundary | Remediated | Drawdown uses decimal price differences before conversion; risk gates remain inclusive. Boundary-neighbor tests are present for security and portfolio risk. |
| M3 duplicate confidence penalties | Remediated | Penalties are deduplicated by `(field, issue kind)` while diagnostic details remain persisted. |
| M4 inconsistent persisted history | Remediated | Format-2 publication and verified reads replay the embedded input, configuration, and captured evidence using the recorded implementation. Tampered analytical output is rejected. |
| M5 provider failure boundary | Remediated | Market admission remains fatal. Per-security validation, retrieval, parsing, and transport failures become critical candidate issues, allowing valid peers to proceed; no empty or synthetic fallback is used. |
| L1 installation/reproducibility | Partially remediated | Configuration is packaged and runtime versions are recorded. Transitive dependencies are still not hash-locked, as documented. |
| L2 policy split | Accepted design debt | Code and configuration are jointly represented by the code/configuration revisions; mathematical constants remain versioned code. |

No unresolved Critical finding was identified in the scoped local application.

## Independent verification results

### Historical prices and sessions

The admission path requires:

- `1d`, USD, and the declared adjustment basis;
- at least 64 observations and the configured recent cutoff;
- positive finite prices, bounded nonnegative integer volume, chronological unique
  bars, and a final bar consistent with provenance;
- every expected session in the requested interval, without imputation;
- a receipt confirming complete coverage through the cutoff.

The XNYS table includes scheduled full-day closures and treats early-close
Fridays as sessions. It explicitly includes the 2025 national day of mourning,
Good Friday, and Thanksgiving. The implementation does not claim to model
symbol-specific halts or other exchanges.

### Provenance and receipts

The typed contracts are provider-independent: providers supply IDs, timestamps,
quality, snapshot, origin, and request coverage rather than a vendor-specific
implementation type. `SUCCESS` and `EMPTY` require complete coverage;
`PARTIAL`, `STALE`, `FAILED`, and `UNAVAILABLE` require reasons. Empty event
coverage is only neutral when the full configured news window is confirmed.
Source and snapshot mismatches are rejected from scoring or allocation.

### Eligibility and capital safety

Critical evidence issues produce exclusion reasons. Allocation and final plan
validation independently require an evidence-backed ranking, no critical issue,
valid recommendation/confidence/risk, matching score fields, matching
classification, and all position, sector, and contribution caps. A candidate
with invalid evidence cannot receive capital; if no candidate qualifies, all
capital remains cash.

Portfolio input requires cash, exact-cent money, unique normalized tickers, and
consistent asset classification. Risk cutoffs are inclusive at the documented
boundaries. Allocation reconciles purchases plus retained cash exactly to the
contribution and enforces the configured reserve.

### Persistence and replay

Format 2 stores the normalized input, configuration snapshot, evidence,
analysis, code revision, provider metadata, runtime versions, and execution
envelope. Publication validates and replays before creating the final file.
`read_verified_run` checks the filename, current code revision, and complete
analysis reproduction from captured evidence; it does not refetch a provider.
Format-1 records are intentionally not promoted by guessing missing provenance
or receipt fields. This is an explicit compatibility boundary, not silent
historical migration.

### Original and regression tests

The current tree contains the original audit checks in
`tests/test_v1_audit.py` and the added remediation coverage in
`tests/test_v1_remediation.py`. The audit test assertions cover the original
four red cases and the independent numerical/end-to-end checks. The
remediation tests cover malformed histories, session closures, provenance
mixing, receipt statuses, failure isolation, risk neighbors, allocation
boundaries, offline CLI execution, tamper rejection, and replay after provider
source removal. The remediation documentation states that the original audit
test file was not edited and that existing financial assertions were retained.

This review did not find an assertion weakened into an expected failure or
skip. A full historical diff of the untracked audit test file against its
pre-remediation source is not available in the current Git history.

### Dependency management

The original Windows failure occurred because `pytest` and `jsonschema` were
only available in an existing environment and were not installed by the
documented project extra. Application imports require `pydantic` and `PyYAML`;
test imports additionally require `pytest` and `jsonschema`.

The resolution was to retain `pydantic==2.11.7` and `PyYAML==6.0.2` as runtime
dependencies and declare `pytest==8.4.1` and `jsonschema==4.24.0` under the
`dev` optional dependency group. The obsolete `test` extra was removed.
README instructions now consistently use `python -m pip install -e
".[dev]"`, with Windows PowerShell, Command Prompt, and direct-interpreter
examples.

## Actual test and execution results

| Check | Result |
|---|---|
| Clean editable install | **Passed** in a new Python 3.12.10 virtual environment with `python -m pip install -e ".[dev]"`. |
| `python -m pip check` | **Passed**: no broken requirements found. |
| `python -m pytest -v` | **Passed**: 114 tests in 3.13 seconds, no skips or expected failures. |
| `python -m src.main` | **Passed**: exit 0; synthetic run persisted and report reconciled `$374.99` purchases plus `$125.01` cash to `$500.00`. |
| Offline execution test | **Passed** as part of the suite; the socket/DNS-denied test completed successfully. |

## Remaining technical debt

- No hash-locked transitive dependency environment.
- XNYS session coverage is bounded to 2024–2026 and does not encode
  symbol-specific halts or every exchange.
- Provider attestations for adjustment basis, instrument mapping, source vintage,
  and completeness still require dataset qualification.
- Run files are not authenticated or encrypted; crash durability and malicious
  writers are outside this scope.
- ETF look-through, execution/share rounding, transaction costs, taxes,
  liquidity, and strategy performance are outside V1.

## Accepted V1 limitations

V1 is an offline, USD, long-only analytical engine with a deterministic
synthetic provider. The observed-data contract is only admitted for the
declared `XNYS_2024_2026` calendar and supported fields. Unsupported dates,
calendars, or incomplete histories must be rejected. Format-1 history remains
archival data and cannot be verified under the format-2 contract.

These limitations are acceptable as release boundaries because they are typed,
documented, and fail closed. They do not authorize a live provider or imply
financial-data correctness or investment performance.

## Mandatory V2 prerequisites

Before an adapter is accepted for observed data:

1. Add a versioned calendar/provider capability for the intended date range and
   exchange, including holidays, early closes, and an explicit policy for
   halts and suspensions.
2. Supply conformance captures proving split-adjustment, currency, instrument
   identity, point-in-time availability, revisions, and complete/empty/failed
   retrieval semantics.
3. Preserve snapshot and source-vintage identity across all market, security,
   fundamental, classification, and event responses.
4. Run the full test suite and both CLI checks in a provisioned Python
   environment, including the socket/DNS-denied offline test.
5. Keep provider failures isolated per candidate while making unusable market
   snapshots fatal; never substitute synthetic or empty data.
6. Verify replay from captured responses after the provider is unavailable or
   has changed.

## Release readiness decision

The implementation is structurally ready to serve as the V2
provider-adapter foundation. The XNYS 2024–2026 limitation is acceptable as an
explicit V1 boundary, and the dependency, installation, test, CLI, and offline
execution conditions have now been completed successfully.

**APPROVED FOR V1 RELEASE AND V2 DEVELOPMENT**

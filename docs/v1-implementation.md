# V1 implementation

Run `python -m src.main` from the repository root. Supply a manual scenario
using `--input`; without one, the command loads the bundled synthetic demo.
See the [README](../README.md) for setup and test commands.

1. Validate the input, strategy and universe.
2. Load deterministic point-in-time market and candidate evidence.
3. Compute technical, equity or fund, event and macro component scores.
4. Rank candidates by raw score; independently assess confidence and risk.
5. Analyze portfolio exposure, overlap, reserve and remaining capacity.
6. Allocate through explicit new-capital rules and independently validate the result.
7. Persist the complete history in `data/runs/` and display a report.

The `src` package separates models, configuration, providers, calculations,
scoring, portfolio decisions, and persistence/reporting. See
[implementation decisions](implementation-decisions.md) for module
responsibilities, APIs and test coverage.

V1 is complete when a local run produces ranked evidence-backed results and a
validated JSON plan whose allocations plus retained cash equal the
contribution exactly. Tests cover formulas, input quality, deterministic
replay, portfolio limits, schema and history publication. The engine requires
no network or credentials after setup. Live collection, LLMs, databases,
performance tracking, backtesting, scheduling and order execution are outside
this release.

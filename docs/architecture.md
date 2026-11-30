# System architecture

The investment engine is a biweekly decision-support system for deploying new
capital. Quantitative calculations, evidence interpretation, portfolio
construction, validation, and presentation have separate responsibilities.

```text
Manual scenario + versioned configuration
  → current portfolio snapshot + synthetic market/evidence provider
  → evidence validation, indicators and event normalization
  → market regime + asset-specific component scores
  → raw ranking, independent confidence and risk
  → portfolio exposure, fit, limits and cash reserve
  → exact allocation validation
  → versioned local JSON run + human-readable report
```

Provider inputs and output contracts use typed models. The application receives
the provider through a local interface. V1 supplies deterministic synthetic
data and rule-based interpretation. `agent/` documents interpretation and
reporting contracts; no prompt is executed. A future provider or analysis
adapter must preserve provenance and cannot overwrite quantitative calculations
or independently determine allocations.

Missing required input or market-level evidence prevents a run. Invalid,
missing, stale or insufficient candidate evidence is recorded and may exclude
that candidate; valid candidates can still be assessed. A report is rendered
from validated structured results. Completed runs are written locally without
overwriting history. Before regime, scoring or correlation calculations,
`src/data/quality.py` checks source vintage, retrieval coverage and the daily
session grid. A receipt belongs to a request, even when there are no rows.
The run stores accepted and rejected typed evidence and diagnostics; an
unparseable security response is represented by its error. Publication
replays the analysis from the captured responses without contacting a provider.

See [the strategy](strategy.md) for intended behavior and
[implementation decisions](implementation-decisions.md) for exact V1 rules.

# Persistent memory

`MemoryStore(root, mode, portfolio_id)` scopes every record to one operating
mode and portfolio. The physical layout is:

```text
data/<mode>/<portfolio-id>/
  memory/context.json
  memory/research_index.json
  portfolio/profile.json
  portfolio/transactions.jsonl
  portfolio/snapshots/
  research/ theses/ decisions/ watchlist/ performance/ simulated/ runs/
```

The confirmed transaction ledger is authoritative. Purchases, sales,
contributions, withdrawals, dividends, fees, imports, and corporate actions
carry unique IDs, explicit confirmation, and Decimal amounts. `ledger()` derives
cash, quantity, and average cost basis; recommendations never call it or alter
it. The context index is derived navigation and can be regenerated with
`rebuild_context()`.

Research records retain source evidence separately from interpretation and
declare observed, synthetic, or generated classification. Refresh dates are
classification hints only: current recommendation evidence must still pass the
existing V1 evidence admission rules. Thesis files are versioned and decision
records retain status history.

Synthetic, research-assisted, and actual modes cannot share records. V1.5 has
no live provider or brokerage integration. Current valuation requires valid
current prices; cost basis alone is not a valuation.


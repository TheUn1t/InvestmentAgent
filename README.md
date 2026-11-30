# Investment Agent

Investment Agent V1 is a local decision-support engine for allocating a new
biweekly contribution. It scores a small universe of U.S. equities and ETFs,
accounts for existing exposure, and recommends dollar allocations or cash.
All market, fund, company, event, and demo portfolio data is synthetic.

## Get started

With Python 3.12 or 3.13, from the repository root:

```shell
python -m venv .venv
```

Activate the environment (`.venv\Scripts\Activate.ps1` on PowerShell or
`source .venv/bin/activate` on POSIX), then run:

```shell
python -m pip install -e ".[test]"
python -m pytest -v
python -m src.main
```

After installation the CLI and tests run offline without credentials.
The CLI prints a report and writes a complete JSON record to `data/runs/`.
Each execution gets a new run ID; the analytical results are reproducible.

Use `--input path/to/input.json` for a manual USD contribution and portfolio
scenario, `--output-dir` for another local history directory, and `--help` for
configuration options. Start with the bundled
[demo input](src/data/fixtures/demo_input.json). Supply `portfolio.cash`
explicitly, including `"0.00"` for a confirmed zero balance. The portfolio snapshot must
be dated consistently with the run input. Use an empty `positions` array for
an explicitly empty portfolio.

## Specifications

- [Architecture](docs/architecture.md) and [data contracts](docs/data-model.md)
- [Investment strategy](docs/strategy.md) and [V1 workflow](docs/v1-implementation.md)
- [Implementation decisions, formulas and limitations](docs/implementation-decisions.md)
- [Independent V1 audit](docs/v1-audit.md) and [remediation results](docs/v1-remediation.md)
- [Investment plan JSON Schema](agent/output_schema.json)

V1 produces research simulations. The strategy has not been backtested. It
does not use live data, LLM services, brokerage services, or cloud infrastructure.

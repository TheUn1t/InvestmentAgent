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

On Windows PowerShell, activate the environment with:

```shell
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -v
python -m src.main
```

If PowerShell execution policy prevents activation, use the environment's
interpreter directly instead:

```shell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m src.main
```

For Windows Command Prompt, activate with `.venv\Scripts\activate.bat` and
then use the same `python -m ...` commands. On POSIX systems, use
`source .venv/bin/activate`.

The runtime dependencies (`pydantic` and `PyYAML`) are declared in the main
project dependencies. Test and development dependencies (`pytest` and
`jsonschema`) are declared in the `dev` optional group. The former `test`
extra was removed so a clean environment has one documented installation
command:

```shell
python -m pip install -e ".[dev]"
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

## V1.5 persistent memory

V1.5 adds local, mode-isolated memory through `src.memory.MemoryStore`.
Confirmed transactions are the source of truth for cash and holdings;
recommendations, profiles, research, theses, and the lightweight context index
are separate auditable records. Synthetic memory is stored separately from
actual memory, and actual data is never initialized with fictitious holdings.

Useful workflows include: “start a new synthetic portfolio”, “remember my
10-year moderate horizon and biweekly contribution”, “recommend how to invest
$500”, “confirm these simulated purchases”, and “review my portfolio and thesis
changes”. See [persistent memory](docs/persistent-memory.md) and the
[testing guide](docs/v1.5-testing-guide.md).

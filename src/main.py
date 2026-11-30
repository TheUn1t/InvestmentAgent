import argparse
import sys
from pathlib import Path
from typing import Sequence

from src.config import ROOT, load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.models.input import RunInput
from src.persistence import create_record, persist_run
from src.pipeline import analyze
from src.reporting import render_report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze a deterministic synthetic investment scenario offline.")
    parser.add_argument("--input", type=Path, default=FIXTURES / "demo_input.json",
                        help="run input JSON (default: the bundled synthetic demo)")
    parser.add_argument("--strategy", type=Path, default=ROOT / "config" / "strategy.yaml",
                        help="strategy YAML")
    parser.add_argument("--universe", type=Path, default=ROOT / "config" / "universe.yaml",
                        help="universe YAML")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd() / "data" / "runs",
                        help="local run-history directory")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.strategy, args.universe)
        run = RunInput.model_validate(read_json(args.input))
        analysis = analyze(run, config, SyntheticProvider())
        record = create_record(analysis)
        path = persist_run(record, args.output_dir)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Investment run failed: {exc}", file=sys.stderr)
        return 1
    print(render_report(record, path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from src.config import load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.main import main
from src.models.input import RunInput
from src.models.results import RunRecord
from src.persistence import create_record, persist_run
from src.pipeline import analyze


@pytest.fixture
def record():
    run = RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))
    return create_record(analyze(run, load_config(), SyntheticProvider()))


def test_history_is_round_trippable_and_existing_runs_are_never_overwritten(record, tmp_path):
    path = persist_run(record, tmp_path)
    original = path.read_bytes()
    assert RunRecord.model_validate_json(original) == record
    assert record.code_version
    assert json.loads(original)["analysis"]["plan"]["available_capital"] == "500.00"
    with pytest.raises(FileExistsError):
        persist_run(record, tmp_path)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def test_concurrent_publication_allows_only_one_writer(record, tmp_path):
    def writer(_):
        try:
            return persist_run(record, tmp_path)
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(writer, range(2)))
    assert results.count(None) == 1
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    assert RunRecord.model_validate_json(files[0].read_bytes()) == record


def test_failed_publication_leaves_no_partial_history(record, tmp_path, monkeypatch):
    def fail(source, target):
        assert Path(source).exists()
        assert not Path(target).exists()
        raise OSError("simulated link failure")

    monkeypatch.setattr("src.persistence.os.link", fail)
    with pytest.raises(OSError, match="simulated link failure"):
        persist_run(record, tmp_path)
    assert not list(tmp_path.iterdir())


def test_path_traversal_run_id_is_rejected(record, tmp_path):
    malicious = record.model_copy(update={"run_id": "../escape"})
    with pytest.raises(ValueError, match="invalid run ID"):
        persist_run(malicious, tmp_path)
    assert not list(tmp_path.iterdir())


def test_cli_writes_report_and_persists_two_independent_runs(tmp_path, capsys):
    argv = ["--output-dir", str(tmp_path)]
    assert main(argv) == 0
    assert main(argv) == 0
    captured = capsys.readouterr()
    assert "SYNTHETIC BIWEEKLY INVESTMENT PLAN" in captured.out
    assert "Ranked securities" in captured.out
    assert "$500.00" in captured.out
    first, second = (RunRecord.model_validate_json(path.read_bytes()) for path in tmp_path.glob("*.json"))
    assert first.run_id != second.run_id
    assert first.analysis == second.analysis


def test_cli_returns_error_and_keeps_history_empty_for_invalid_input(tmp_path, capsys):
    input_path = tmp_path / "invalid.json"
    input_path.write_text('{"available_capital":"-1.00"}', encoding="utf-8")
    output_dir = tmp_path / "runs"
    assert main(["--input", str(input_path), "--output-dir", str(output_dir)]) == 1
    assert "Investment run failed:" in capsys.readouterr().err
    assert not output_dir.exists()

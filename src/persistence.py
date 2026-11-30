import hashlib
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from uuid import uuid4

from src.models.results import AnalysisResult, RunRecord

RUN_ID = re.compile(r"[0-9a-f]{32}")


def code_version() -> str | None:
    package_dir = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    sources = sorted(package_dir.rglob("*.py"))
    if not sources:
        return None
    for source in sources:
        digest.update(source.relative_to(package_dir).as_posix().encode())
        digest.update(b"\0")
        digest.update(source.read_bytes())
        digest.update(b"\0")
    try:
        release = version("investment-agent")
    except PackageNotFoundError:
        release = "source"
    return f"{release}+sha256.{digest.hexdigest()}"


def create_record(analysis: AnalysisResult) -> RunRecord:
    return RunRecord(run_id=uuid4().hex, executed_at=datetime.now(UTC),
                     code_version=code_version(), analysis=analysis)


def persist_run(record: RunRecord, directory: Path) -> Path:
    if not RUN_ID.fullmatch(record.run_id):
        raise ValueError("invalid run ID for persistence")
    document = json.dumps(record.model_dump(mode="json"), sort_keys=True, indent=2,
                          ensure_ascii=False, allow_nan=False) + "\n"
    RunRecord.model_validate_json(document)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = directory / f"{record.run_id}.json"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=directory, prefix=".pending-", suffix=".tmp",
                                         delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(document.encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        # A same-directory hard link publishes a complete file and fails if the target exists.
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return target

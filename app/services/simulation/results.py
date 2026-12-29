import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import obstore.exceptions

from app.chart_schema import CHARTS_NAME, ChartDocument
from app.log_config import get_logger
from app.models import RunFile, SimulationRun
from app.run_results import read_run_metadata
from app.schemas import ResultFile, ResultRun

log = get_logger(__name__)

COMPLETED_OUTCOMES = frozenset({"complete", "partial", "legacy"})


@dataclass(frozen=True)
class RetentionCleanupReport:
    """Outcome of a best-effort artifact retention pass."""

    deleted_run_ids: tuple[str, ...] = ()
    inaccessible_run_ids: tuple[str, ...] = ()


def run_scenario_id(record: SimulationRun | None, metadata: dict) -> str | None:
    if record is not None and record.scenario_id is not None:
        return record.scenario_id
    if record is None and metadata.get("is_demo") is True:
        return None
    return metadata.get("scenario_id")


def result_directory(eval_dir: Path, run_id: str) -> Path:
    root = eval_dir.resolve()
    path = root / run_id
    if (
        not run_id
        or ".." in run_id
        or any(char in run_id for char in "/\\:")
        or path.is_symlink()
        or path.resolve().parent != root
    ):
        raise ValueError("Invalid run_id")
    return path


def result_file_url(run_id: str, filename: str) -> str:
    return f"/api/results/{quote(run_id, safe='')}/files/{quote(filename, safe='')}"


def artifact_kind(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".png":
        return "image"
    if suffix in {".log", ".txt"}:
        return "log"
    if suffix in {".yaml", ".yml"}:
        return "configuration"
    if suffix == ".json":
        return "data"
    return "file"


def file_entries(files: Sequence[RunFile]) -> list[ResultFile]:
    return [
        ResultFile(
            filename=file.name,
            url=result_file_url(file.run_id, file.name),
            size_bytes=file.size,
            content_type=file.content_type,
            kind=artifact_kind(file.name),
            modified_at=file.created_at.timestamp(),
        )
        for file in files
    ]


def list_completed_runs(
    eval_dir: Path,
    file_counts: dict[str, int],
    *,
    can_read: Callable[[str, dict], bool],
    active_run_id: str | None = None,
) -> list[ResultRun]:
    if not eval_dir.exists():
        return []

    runs: list[ResultRun] = []
    for entry in eval_dir.iterdir():
        if (
            not entry.is_dir()
            or entry.is_symlink()
            or ".." in entry.name
            or any(char in entry.name for char in "/\\:")
        ):
            continue
        metadata = read_run_metadata(entry)
        if metadata.get("outcome") not in COMPLETED_OUTCOMES:
            continue
        if entry.name == active_run_id or not can_read(entry.name, metadata):
            continue
        runs.append(
            ResultRun(
                run_id=entry.name,
                files_count=file_counts.get(entry.name, 0),
                modified_at=entry.stat().st_mtime,
                outcome=metadata.get("outcome", "legacy"),
                is_demo=metadata.get("is_demo") is True,
                tick=metadata.get("tick"),
                max_ticks=metadata.get("max_ticks"),
                scenario_name=metadata.get("scenario_name"),
                scenario_id=metadata.get("scenario_id"),
            )
        )
    return sorted(runs, key=lambda run: run.modified_at, reverse=True)


def read_chart_data(
    read: Callable[[RunFile], bytes], files: Sequence[RunFile]
) -> tuple[ChartDocument | None, str | None]:
    chart = next((file for file in files if file.name == CHARTS_NAME), None)
    if chart is None:
        return None, None
    try:
        data = ChartDocument.model_validate_json(read(chart))
        if data.run_id != chart.run_id:
            raise ValueError("Chart run_id does not match its run")
        return data, None
    except (OSError, ValueError, obstore.exceptions.BaseError):
        log.warning("Cannot read chart data for run_id=%s", chart.run_id, exc_info=True)
        return (
            None,
            "Chart data could not be read. Other result files can still be downloaded.",
        )


def cleanup_expired_result_directories(
    eval_dir: Path,
    retention_days: int,
    *,
    delete_files: Callable[[str], None],
    protected_run_ids: frozenset[str] = frozenset(),
    now: datetime | None = None,
) -> RetentionCleanupReport:
    if not eval_dir.exists():
        return RetentionCleanupReport()

    cutoff = (now or datetime.now()) - timedelta(days=retention_days)
    deleted: list[str] = []
    inaccessible: list[str] = []
    try:
        entries = list(eval_dir.iterdir())
    except OSError:
        return RetentionCleanupReport(inaccessible_run_ids=(str(eval_dir),))

    for entry in entries:
        try:
            is_expired_directory = (
                entry.is_dir()
                and not entry.is_symlink()
                and entry.name not in protected_run_ids
                and datetime.fromtimestamp(entry.stat().st_mtime) < cutoff
            )
        except OSError:
            inaccessible.append(entry.name)
            continue
        if not is_expired_directory:
            continue

        delete_files(entry.name)
        try:
            shutil.rmtree(entry)
        except OSError:
            inaccessible.append(entry.name)
        else:
            deleted.append(entry.name)

    return RetentionCleanupReport(
        deleted_run_ids=tuple(deleted),
        inaccessible_run_ids=tuple(inaccessible),
    )

import shutil
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.auth import RunReadAccess, require_roles
from app.log_config import get_logger
from app.models import SimulationRun
from app.rate_limit import limiter
from app.run_results import read_run_metadata
from app.schemas import ResultsResponse
from app.services.simulation.repository import RunFileRepository
from app.services.simulation.results import (
    COMPLETED_OUTCOMES,
    file_entries,
    read_chart_data,
    run_scenario_id,
)
from app.services.simulation.run_files import RunFiles


def add_result_routes(
    router: APIRouter,
    *,
    result_directory: Callable[[str], Path],
    run_files: Callable[[], RunFiles],
    file_repository: Callable[[], RunFileRepository],
    get_run: Callable[[str], SimulationRun | None],
    is_legacy_run_active: Callable[[str], bool],
) -> None:
    log = get_logger(__name__)

    def readable_result(run_id: str, can_read: RunReadAccess):
        path = result_directory(run_id)
        if not path.is_dir():
            raise HTTPException(status_code=404, detail="Results not found")
        record = get_run(run_id)
        metadata = read_run_metadata(path)
        if not can_read(run_scenario_id(record, metadata)):
            raise HTTPException(status_code=404, detail="Results not found")
        return record, metadata

    @router.get("/results/{run_id}", response_model=ResultsResponse)
    @limiter.limit("30/minute")
    def list_results(request: Request, run_id: str, can_read: RunReadAccess):
        record, metadata = readable_result(run_id, can_read)
        if record is not None and record.status in {"running", "stopping"}:
            raise HTTPException(status_code=409, detail="Simulation is still running")
        if record is None and is_legacy_run_active(run_id):
            raise HTTPException(status_code=409, detail="Simulation is still running")
        if metadata.get("outcome") not in COMPLETED_OUTCOMES:
            raise HTTPException(
                status_code=404, detail="No completed results for this run"
            )

        files = file_repository().list(run_id)
        data, data_error = read_chart_data(run_files().read, files)
        return ResultsResponse(
            files=file_entries(files), run_id=run_id, data=data, data_error=data_error
        )

    @router.get("/results/{run_id}/files/{filename}")
    @limiter.limit("30/minute")
    def get_result_file(
        request: Request, run_id: str, filename: str, can_read: RunReadAccess
    ):
        readable_result(run_id, can_read)
        file = file_repository().get(run_id, filename)
        if file is None:
            raise HTTPException(status_code=404, detail="Result file not found")
        content = run_files().open(file)
        return StreamingResponse(
            content,
            media_type=file.content_type,
            headers={"Content-Length": str(content.meta["size"])},
        )

    @router.delete(
        "/results/{run_id}",
        dependencies=[Depends(require_roles("admin", "operator"))],
    )
    @limiter.limit("10/minute")
    def delete_results(request: Request, run_id: str):
        path = result_directory(run_id)
        record = get_run(run_id)
        if record is not None and record.status in {"running", "stopping"}:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete results of a running simulation",
            )
        if record is not None and record.status == "queued":
            raise HTTPException(
                status_code=409,
                detail="Cannot delete results of a queued simulation",
            )
        if record is None and is_legacy_run_active(run_id):
            raise HTTPException(
                status_code=409,
                detail="Cannot delete results of a running simulation",
            )
        if not path.is_dir():
            raise HTTPException(status_code=404, detail="Results not found")
        run_files().delete(run_id)
        shutil.rmtree(path)
        log.info("Deleted results for run_id=%s", run_id)
        return {"deleted": run_id}

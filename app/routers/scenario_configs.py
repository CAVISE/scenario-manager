"""Download simulator configs built from a saved scenario."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.auth import ScenarioAccessCheck, require_roles
from app.dependencies import get_scenario_config_service
from app.rate_limit import limiter
from app.schemas import ConfigGeneratorInfo, ScenarioValidationIssue
from app.config_generation.catalog import default_generators
from app.config_generation.generator import GenerationError
from app.services.scenario_config_service import (
    ConfigDownload,
    ScenarioConfigService,
    UnknownConfigError,
)

router = APIRouter(
    tags=["configs"],
    dependencies=[Depends(require_roles("admin", "operator", "viewer"))],
)
ConfigService = Annotated[ScenarioConfigService, Depends(get_scenario_config_service)]
Revision = Annotated[
    int | None,
    Query(ge=1, description="Version number; the default version without one"),
]


@router.get("/v1/config-generators", response_model=list[ConfigGeneratorInfo])
def list_config_generators():
    return [
        ConfigGeneratorInfo(
            key=generator.key,
            title=generator.title,
            files=list(generator.files),
        )
        for generator in default_generators().values()
    ]


@router.get("/v1/scenarios/{scenario_id}/configs.zip")
@limiter.limit("30/minute")
def download_config_archive(
    request: Request,
    scenario_id: str,
    service: ConfigService,
    check_access: ScenarioAccessCheck,
    revision: Revision = None,
):
    """Files of every generator that can build the scenario; the others are
    named in X-Skipped-Generators and explained in SKIPPED.txt."""
    check_access("reader")
    return _download(service.archive(scenario_id, revision))


@router.get("/v1/scenarios/{scenario_id}/configs/{generator}/{file}")
@limiter.limit("60/minute")
def download_config_file(
    request: Request,
    scenario_id: str,
    generator: str,
    file: str,
    service: ConfigService,
    check_access: ScenarioAccessCheck,
    revision: Revision = None,
):
    check_access("reader")
    with _http_errors(generator):
        return _download(service.file(scenario_id, generator, file, revision))


def _download(download: ConfigDownload) -> Response:
    headers = {
        "Content-Disposition": f'attachment; filename="{download.name}"',
    }
    if download.skipped:
        headers["X-Skipped-Generators"] = ",".join(download.skipped)
    return Response(download.content, media_type=download.media_type, headers=headers)


@contextmanager
def _http_errors(generator: str) -> Iterator[None]:
    try:
        yield
    except UnknownConfigError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GenerationError as exc:
        issue = ScenarioValidationIssue(
            code=exc.code, message=str(exc), path=[generator]
        )
        raise HTTPException(
            status_code=422, detail={"issues": [issue.model_dump()]}
        ) from exc

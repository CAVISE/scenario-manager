"""Download simulator configs built from a saved scenario."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.auth import require_roles
from app.dependencies import get_scenario_config_service
from app.rate_limit import limiter
from app.schemas import ConfigFileInfo, ConfigGeneratorInfo, ScenarioValidationIssue
from app.config_generation.catalog import default_generators
from app.services.scenario_config_service import (
    ConfigDownload,
    ConfigGenerationError,
    ScenarioConfigService,
    UnknownConfigError,
)
from app.services.scenario_documents import (
    RevisionMismatchError,
    ScenarioNotFoundError,
)

router = APIRouter(
    tags=["configs"],
    dependencies=[Depends(require_roles("admin", "operator", "viewer"))],
)
ConfigService = Annotated[ScenarioConfigService, Depends(get_scenario_config_service)]
Revision = Annotated[
    int | None,
    Query(ge=1, description="Fail with 409 unless the scenario is at this revision"),
]


@router.get("/v1/config-generators", response_model=list[ConfigGeneratorInfo])
def list_config_generators():
    return [
        ConfigGeneratorInfo(
            key=generator.key,
            title=generator.title,
            files=[ConfigFileInfo(key=f.key, title=f.title) for f in generator.files],
        )
        for generator in default_generators().values()
    ]


@router.get("/v1/scenarios/{scenario_id}/configs.zip")
@limiter.limit("30/minute")
def download_config_archive(
    request: Request,
    scenario_id: str,
    service: ConfigService,
    revision: Revision = None,
    generator: Annotated[list[str] | None, Query()] = None,
):
    """All files of the given generators. With none given, every generator that
    can build the scenario; the others are named in X-Skipped-Generators and
    explained in SKIPPED.txt."""
    with _http_errors():
        return _download(service.archive(scenario_id, generator or (), revision))


@router.get("/v1/scenarios/{scenario_id}/configs/{generator}/{file}")
@limiter.limit("60/minute")
def download_config_file(
    request: Request,
    scenario_id: str,
    generator: str,
    file: str,
    service: ConfigService,
    revision: Revision = None,
):
    with _http_errors():
        return _download(service.file(scenario_id, generator, file, revision))


def _download(download: ConfigDownload) -> Response:
    headers = {
        "Content-Disposition": f'attachment; filename="{download.name}"',
        # Weak: equal for a revision, not byte-identical across releases.
        "ETag": f'W/"{download.revision}"',
    }
    if download.skipped:
        headers["X-Skipped-Generators"] = ",".join(download.skipped)
    return Response(download.content, media_type=download.media_type, headers=headers)


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except (ScenarioNotFoundError, UnknownConfigError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionMismatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ConfigGenerationError as exc:
        issues = [
            ScenarioValidationIssue(
                code=issue.code, message=issue.message, path=[issue.generator]
            ).model_dump()
            for issue in exc.issues
        ]
        raise HTTPException(status_code=422, detail={"issues": issues}) from exc

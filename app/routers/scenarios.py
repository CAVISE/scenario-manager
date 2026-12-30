import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.auth import AuthenticatedUser, require_roles
from app.dependencies import get_scenario_access_service, get_scenario_service
from app.schemas import (
    ScenarioAccessCreate,
    ScenarioAccessUpdate,
    ScenarioDetail,
    ScenarioMutationResponse,
    ScenarioPage,
    ScenarioParticipant,
    ScenarioVersionDetail,
    ScenarioVersionMutationResponse,
    ScenarioVersionPage,
    UpdateScenarioRequest,
    UploadScenarioRequest,
)
from app.services.scenario_access_service import (
    ScenarioAccessService,
    ScenarioConflictError,
    ScenarioNotFoundError,
    ScenarioPermissionError,
)
from app.services.scenario_service import (
    InvalidScenarioContentError,
    MissingScenarioHistoryError,
    ScenarioService,
)

router = APIRouter(tags=["scenarios"])
ScenarioServiceDependency = Annotated[ScenarioService, Depends(get_scenario_service)]
AccessDependency = Annotated[
    ScenarioAccessService, Depends(get_scenario_access_service)
]


def get_scenario_user_id(
    user: Annotated[
        AuthenticatedUser, Depends(require_roles("admin", "operator", "viewer"))
    ],
    access: AccessDependency,
) -> int:
    return access.resolve_user_id(user.id)


ScenarioUserId = Annotated[int, Depends(get_scenario_user_id)]


@router.get("/v1/scenarios", response_model=ScenarioPage)
def list_scenarios_v1(
    service: ScenarioServiceDependency,
    user_id: ScenarioUserId,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    return service.list_scenarios(user_id, offset, limit)


@router.get("/v1/scenarios/{scenario_id}", response_model=ScenarioDetail)
def get_scenario_v1(
    scenario_id: str, service: ScenarioServiceDependency, user_id: ScenarioUserId
):
    try:
        return service.get_scenario(scenario_id, user_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/v1/scenarios/{scenario_id}/versions", response_model=ScenarioVersionPage)
def list_scenario_versions_v1(
    scenario_id: str,
    service: ScenarioServiceDependency,
    user_id: ScenarioUserId,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        return service.list_versions(scenario_id, user_id, offset, limit)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/v1/scenarios/{scenario_id}/versions/{number}",
    response_model=ScenarioVersionDetail,
)
def get_scenario_version_v1(
    scenario_id: str,
    number: Annotated[int, Path(ge=1)],
    service: ScenarioServiceDependency,
    user_id: ScenarioUserId,
):
    try:
        return service.get_version(scenario_id, number, user_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/v1/scenarios/{scenario_id}/versions/{number}/default", status_code=204)
def set_default_version_v1(
    scenario_id: str,
    number: Annotated[int, Path(ge=1)],
    service: ScenarioServiceDependency,
    user_id: ScenarioUserId,
):
    try:
        service.set_default_version(scenario_id, number, user_id=user_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post(
    "/v1/scenarios",
    response_model=ScenarioMutationResponse,
    status_code=201,
)
def create_scenario_v1(
    body: UploadScenarioRequest,
    service: ScenarioServiceDependency,
    user: Annotated[AuthenticatedUser, Depends(require_roles("admin", "operator"))],
):
    try:
        scenario_id = service.create_scenario(body, user_id=user.id)
    except ScenarioConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InvalidScenarioContentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValidationError as exc:
        raise _scenario_error(exc) from exc

    return ScenarioMutationResponse(
        status="success",
        message="Scenario created",
        scenario_id=scenario_id,
        revision=1,
    )


@router.patch(
    "/v1/scenarios/{scenario_id}",
    response_model=ScenarioVersionMutationResponse,
)
def update_scenario_v1(
    scenario_id: str,
    body: UpdateScenarioRequest,
    service: ScenarioServiceDependency,
    user_id: ScenarioUserId,
    idempotency_key: Annotated[
        uuid.UUID | None,
        Header(description="Reuse the UUID when retrying the same save."),
    ] = None,
):
    if scenario_id != body.scenario_id:
        raise HTTPException(status_code=400, detail="scenario_id does not match URL")
    try:
        version_id, number = service.update_scenario(
            body, user_id=user_id, idempotency_key=idempotency_key
        )
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ScenarioConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InvalidScenarioContentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValidationError as exc:
        raise _scenario_error(exc) from exc
    except MissingScenarioHistoryError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return ScenarioVersionMutationResponse(
        status="success",
        message="Scenario updated",
        scenario_id=scenario_id,
        revision=number,
        version_id=version_id,
    )


@router.delete(
    "/v1/scenarios/{scenario_id}",
    response_model=ScenarioMutationResponse,
)
def delete_scenario_v1(
    scenario_id: str, service: ScenarioServiceDependency, user_id: ScenarioUserId
):
    try:
        service.delete_scenario(scenario_id, user_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return ScenarioMutationResponse(
        status="success",
        message="Scenario deleted",
        scenario_id=scenario_id,
    )


@router.get(
    "/v1/scenarios/{scenario_id}/access", response_model=list[ScenarioParticipant]
)
def list_scenario_access_v1(
    scenario_id: str, access: AccessDependency, user_id: ScenarioUserId
):
    try:
        return access.list_participants(scenario_id, user_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post(
    "/v1/scenarios/{scenario_id}/access",
    response_model=ScenarioParticipant,
    status_code=201,
)
def grant_scenario_access_v1(
    scenario_id: str,
    body: ScenarioAccessCreate,
    access: AccessDependency,
    user_id: ScenarioUserId,
):
    try:
        return access.grant(scenario_id, user_id, body)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ScenarioConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/v1/scenarios/{scenario_id}/access/{participant_id}", status_code=204)
def update_scenario_access_v1(
    scenario_id: str,
    participant_id: Annotated[int, Path(ge=1)],
    body: ScenarioAccessUpdate,
    access: AccessDependency,
    user_id: ScenarioUserId,
):
    try:
        access.update(scenario_id, user_id, participant_id, body)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.delete("/v1/scenarios/{scenario_id}/access/{participant_id}", status_code=204)
def revoke_scenario_access_v1(
    scenario_id: str,
    participant_id: Annotated[int, Path(ge=1)],
    access: AccessDependency,
    user_id: ScenarioUserId,
):
    try:
        access.revoke(scenario_id, user_id, participant_id)
    except ScenarioNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScenarioPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


def _scenario_error(exc: ValidationError) -> RequestValidationError:
    errors = exc.errors(include_url=False, include_context=False)
    return RequestValidationError(
        [{**error, "loc": ("body", "scenario", *error["loc"])} for error in errors]
    )

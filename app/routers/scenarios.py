import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import CursorResult, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_session
from app.auth import require_roles
from app.log_config import get_logger
from app.maps.files import MapFiles
from app.models import Scenario, SimulationRun
from app.scenario_format.content import (
    parse_stored_blob,
    OlderFormatError,
    prepare_scenario_blob,
    read_scenario_content,
)
from app.scenario_validation import extract_scenario_groups, normalize_optional_str
from app.schemas import (
    ScenarioDetail,
    ScenarioMutationResponse,
    ScenarioPage,
    ScenarioSummary,
    UpdateScenarioRequest,
    UploadScenarioRequest,
)
from app.storage import get_store

router = APIRouter(
    tags=["scenarios"],
    dependencies=[Depends(require_roles("admin", "operator", "viewer"))],
)
log = get_logger(__name__)
DatabaseSession = Annotated[Session, Depends(get_session)]


def _prepare_blob(
    scenario: dict | list | None,
    previous_text: str | None = None,
    keep_offsets: bool = True,
) -> dict[str, Any]:
    previous = parse_stored_blob(previous_text)
    if isinstance(previous, dict) and not keep_offsets:
        previous.pop("map_offsets", None)
    try:
        return prepare_scenario_blob(scenario, previous=previous)
    except OlderFormatError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_context=False)
        raise RequestValidationError(
            [{**error, "loc": ("body", "scenario", *error["loc"])} for error in errors]
        ) from exc


def _scenario_text_has_content(scenario_text: str | None) -> bool:
    """Whether a stored Scenario.scenario_text represents a scene with
    actual cars/RSUs/pedestrians placed, for update_scenario's
    accidental-wipe guard.

    Deliberately conservative: anything that can't be positively shown
    to be empty is treated as having content, so the guard fails closed
    (blocks and asks for explicit_clear) rather than failing open and
    letting real data through undetected. This covers stored rows with
    malformed/legacy JSON the same way load_scenario already tolerates
    them (see test_load_scenario_handles_invalid_json_text) -- unparsable
    text is not proof of emptiness, so it counts as content here.
    """
    if not scenario_text or scenario_text in ("{}", "null", "[]"):
        return False
    try:
        parsed = json.loads(scenario_text)
    except (TypeError, ValueError):
        return True
    try:
        groups = extract_scenario_groups(parsed)
    except ValueError:
        return True
    return any(g.get("path") for g in groups)


@router.get("/v1/scenarios", response_model=ScenarioPage)
def list_scenarios_v1(
    session: DatabaseSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    rows = session.scalars(
        select(Scenario)
        .order_by(Scenario.updated_at.desc(), Scenario.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    total = session.scalar(select(func.count()).select_from(Scenario)) or 0
    return ScenarioPage(
        items=[
            ScenarioSummary(
                id=row.id,
                scenario_id=str(row.scenario_id),
                name=row.name_of_scenario,
                preview=row.preview,
                annotation=row.annotation,
            )
            for row in rows
        ],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/v1/scenarios/{scenario_id}", response_model=ScenarioDetail)
def get_scenario_v1(scenario_id: str, session: DatabaseSession):
    return _get_scenario_detail(scenario_id, session)


@router.post(
    "/v1/scenarios",
    response_model=ScenarioMutationResponse,
    status_code=201,
    dependencies=[Depends(require_roles("admin", "operator"))],
)
def create_scenario_v1(body: UploadScenarioRequest, session: DatabaseSession):
    return _create_scenario(body, session)


@router.patch(
    "/v1/scenarios/{scenario_id}",
    response_model=ScenarioMutationResponse,
    dependencies=[Depends(require_roles("admin", "operator"))],
)
def update_scenario_v1(
    scenario_id: str, body: UpdateScenarioRequest, session: DatabaseSession
):
    if scenario_id != body.scenario_id:
        raise HTTPException(status_code=400, detail="scenario_id does not match URL")
    return _update_scenario(body, session)


@router.delete(
    "/v1/scenarios/{scenario_id}",
    response_model=ScenarioMutationResponse,
    dependencies=[Depends(require_roles("admin", "operator"))],
)
def delete_scenario_v1(scenario_id: str, session: DatabaseSession):
    return _delete_scenario(scenario_id, session)


def _get_scenario_detail(scenario_id: str, session: DatabaseSession) -> ScenarioDetail:
    log.info("action=get_scenario scenario_id=%s", scenario_id)
    row = session.scalar(select(Scenario).where(Scenario.scenario_id == scenario_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Scenario not found")

    scenario_text = row.scenario_text
    if scenario_text:
        try:
            scenario_text = json.loads(scenario_text)
        except json.JSONDecodeError:
            pass

    return ScenarioDetail(
        id=row.id,
        revision=row.revision,
        scenario_id=str(row.scenario_id),
        name_of_scenario=row.name_of_scenario,
        scenario_text=scenario_text,
        preview=row.preview,
        annotation=row.annotation,
        file_=MapFiles(get_store()).read(row.map_sha256) if row.map_sha256 else None,
        map=row.map,
        content=read_scenario_content(scenario_text),
    )


def _create_scenario(
    body: UploadScenarioRequest, session: DatabaseSession
) -> ScenarioMutationResponse:
    log.info("action=create_scenario name=%s", body.name_of_scenario)

    scenario_id = body.scenario_id or uuid.uuid4().hex
    if body.scenario_id:
        existing_id = session.scalar(
            select(Scenario.id).where(Scenario.scenario_id == scenario_id)
        )
        if existing_id is not None:
            raise HTTPException(
                status_code=409,
                detail="Scenario with this ID already exists",
            )

    row = Scenario(
        scenario_id=scenario_id,
        name_of_scenario=body.name_of_scenario,
        scenario_text=json.dumps(_prepare_blob(body.scenario)),
        preview=body.preview,
        annotation=body.description,
        map_sha256=MapFiles(get_store()).save(body.file_) if body.file_ else None,
        map=body.map,
    )
    session.add(row)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Scenario with this ID already exists",
        ) from exc

    return ScenarioMutationResponse(
        status="success",
        message="Scenario created",
        scenario_id=scenario_id,
        revision=row.revision,
    )


def _update_scenario(
    body: UpdateScenarioRequest, session: DatabaseSession
) -> ScenarioMutationResponse:
    log.info("action=update_scenario scenario_id=%s", body.scenario_id)
    row = session.scalar(
        select(Scenario).where(Scenario.scenario_id == body.scenario_id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Scenario not found")
    if body.expected_revision is not None and row.revision != body.expected_revision:
        raise HTTPException(
            status_code=409,
            detail="Scenario was changed in another session; reload before saving",
        )

    incoming_groups = extract_scenario_groups(body.scenario)
    incoming_is_empty = not incoming_groups or all(
        not g.get("path") for g in incoming_groups
    )
    had_existing_content = _scenario_text_has_content(row.scenario_text)
    if (
        body.scenario is not None
        and incoming_is_empty
        and had_existing_content
        and not body.explicit_clear
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Scenario '{body.scenario_id}' already has cars/RSUs/"
                f"pedestrians placed, and this save would replace them "
                f"with an empty scene. If that's intentional, resend "
                f"with explicit_clear=true. Otherwise, this save was "
                f"about to silently erase existing content."
            ),
        )

    incoming_map = normalize_optional_str(body.map)
    stored_map = normalize_optional_str(row.map)
    map_changed = incoming_map is not None and incoming_map != stored_map
    can_explicitly_clear_for_map_change = body.explicit_clear and incoming_is_empty
    if (
        body.scenario is not None
        and map_changed
        and had_existing_content
        and not can_explicitly_clear_for_map_change
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "A saved scenario with placed objects cannot change maps. "
                "Choose the new map in the editor to create a new draft."
            ),
        )

    # Offsets belong to the stored map; a new map or OpenDRIVE drops them.
    old_sha256 = row.map_sha256
    if body.file_ is not None:
        row.map_sha256 = MapFiles(get_store()).save(body.file_)
    same_map = not map_changed and row.map_sha256 == old_sha256
    if body.scenario is not None:
        blob = _prepare_blob(
            body.scenario, previous_text=row.scenario_text, keep_offsets=same_map
        )
        row.scenario_text = json.dumps(blob)
    elif not same_map:
        stored = parse_stored_blob(row.scenario_text)
        if isinstance(stored, dict) and stored.pop("map_offsets", None) is not None:
            row.scenario_text = json.dumps(stored)
    if body.scenario_name is not None:
        row.name_of_scenario = body.scenario_name
    if "preview" in body.model_fields_set:
        row.preview = body.preview
    if body.annotation is not None:
        row.annotation = body.annotation
    if body.map is not None:
        row.map = body.map
    # Bump only the revision this request read: a concurrent save that got
    # there first makes this one a conflict instead of overwriting it.
    bumped: CursorResult[Any] = session.execute(  # type: ignore[assignment]
        update(Scenario)
        .where(Scenario.id == row.id, Scenario.revision == row.revision)
        .values(revision=Scenario.revision + 1)
        .execution_options(synchronize_session="fetch")
    )
    if bumped.rowcount != 1:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Scenario was changed in another session; reload before saving",
        )
    session.commit()
    _delete_unused_map(session, old_sha256)

    return ScenarioMutationResponse(
        status="success",
        message="Scenario updated",
        scenario_id=body.scenario_id,
        revision=row.revision,
        warning=None,
    )


def _delete_scenario(
    scenario_id: str, session: DatabaseSession
) -> ScenarioMutationResponse:
    log.info("action=delete_scenario scenario_id=%s", scenario_id)
    row = session.scalar(select(Scenario).where(Scenario.scenario_id == scenario_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Scenario not found")

    sha256 = row.map_sha256
    session.delete(row)
    session.commit()
    _delete_unused_map(session, sha256)
    return ScenarioMutationResponse(
        status="success",
        message="Scenario deleted",
        scenario_id=scenario_id,
    )


def _delete_unused_map(session: Session, sha256: str | None) -> None:
    used = or_(
        exists().where(Scenario.map_sha256 == sha256),
        exists().where(SimulationRun.map_sha256 == sha256),
    )
    if sha256 and not session.scalar(select(used)):
        MapFiles(get_store()).delete(sha256)

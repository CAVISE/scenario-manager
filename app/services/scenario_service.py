import hashlib
import json
import uuid

from app.log_config import get_logger
from app.maps.files import MapFiles
from app.models import Scenario, ScenarioVersion
from app.repositories.scenario_repository_interface import IScenarioRepository
from app.scenario_format.content import (
    OlderFormatError,
    prepare_scenario_blob,
    read_scenario_content,
)
from app.scenario_validation import (
    extract_scenario_groups,
    normalize_optional_str,
    validate_scenario_jsonb,
)
from app.schemas import (
    ScenarioDetail,
    ScenarioPage,
    ScenarioSummary,
    ScenarioVersionDetail,
    ScenarioVersionPage,
    ScenarioVersionSummary,
    UpdateScenarioRequest,
    UploadScenarioRequest,
)
from app.services.scenario_access_service import (
    ScenarioAccessService,
    ScenarioConflictError,
    ScenarioNotFoundError,
    ScenarioPermissionError,
)

log = get_logger(__name__)


class InvalidScenarioContentError(Exception):
    pass


class MissingScenarioHistoryError(Exception):
    pass


def _prepare_content(
    scenario: dict | list | None, previous: dict | None = None
) -> dict:
    try:
        validate_scenario_jsonb(scenario)
    except ValueError as exc:
        raise InvalidScenarioContentError(str(exc)) from exc
    try:
        return prepare_scenario_blob(scenario, previous=previous)
    except OlderFormatError as exc:
        raise ScenarioConflictError(str(exc)) from exc


def _has_content(content: object) -> bool:
    try:
        return any(group.get("path") for group in extract_scenario_groups(content))
    except ValueError:
        return True


class ScenarioService:
    def __init__(
        self,
        repository: IScenarioRepository,
        access: ScenarioAccessService,
        maps: MapFiles,
    ):
        self.access = access
        self.repository = repository
        self.maps = maps

    def list_scenarios(self, user_id: int, offset: int, limit: int) -> ScenarioPage:
        rows, total = self.repository.list_scenarios(user_id, offset, limit)
        return ScenarioPage(
            items=[
                ScenarioSummary(
                    owner_id=row["owner_id"],
                    role="owner"
                    if row["owner_id"] == user_id
                    else row["assigned_role"],
                    id=row["id"],
                    scenario_id=str(row["scenario_id"]),
                    name=row["name"],
                    preview=row["preview"],
                    annotation=row["annotation"],
                )
                for row in rows
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    def get_scenario(self, scenario_id: str, user_id: int) -> ScenarioDetail:
        log.info("action=get_scenario scenario_id=%s", scenario_id)
        scenario, role = self.access.require(scenario_id, user_id)
        row = self.repository.get_scenario_detail(scenario_id)
        if row is None:
            raise ScenarioNotFoundError("Scenario not found")
        opendrive = self.maps.read(row.pop("map_key"))
        return ScenarioDetail(
            **row,
            file_=opendrive,
            content=read_scenario_content(row["scenario_text"]),
            owner_id=scenario.owner_id,
            role=role,
        )

    def list_versions(
        self, scenario_id: str, user_id: int, offset: int, limit: int
    ) -> ScenarioVersionPage:
        self.access.require(scenario_id, user_id)
        page = self.repository.list_versions(scenario_id, offset, limit)
        if page is None:
            raise ScenarioNotFoundError("Scenario not found")
        rows, total, latest_revision, default_version_id = page
        return ScenarioVersionPage(
            items=[ScenarioVersionSummary(**row) for row in rows],
            total=total,
            offset=offset,
            limit=limit,
            latest_revision=latest_revision,
            default_version_id=default_version_id,
        )

    def get_version(
        self, scenario_id: str, number: int, user_id: int
    ) -> ScenarioVersionDetail:
        self.access.require(scenario_id, user_id)
        row = self.repository.get_version_detail(scenario_id, number)
        if row is None:
            raise ScenarioNotFoundError("Scenario version not found")
        opendrive = self.maps.read(row.pop("map_key"))
        return ScenarioVersionDetail(
            **row, file_=opendrive, editor_content=read_scenario_content(row["content"])
        )

    def set_default_version(
        self, scenario_id: str, number: int, *, user_id: int
    ) -> None:
        scenario, _ = self.access.require(
            scenario_id, user_id, "owner", for_update=True
        )
        if not self.repository.set_default_version(scenario, number):
            raise ScenarioNotFoundError("Scenario version not found")

    def create_scenario(
        self, body: UploadScenarioRequest, *, user_id: int | None
    ) -> str:
        log.info("action=create_scenario name=%s", body.name_of_scenario)

        scenario_id = body.scenario_id or uuid.uuid4().hex
        if body.scenario_id and self.repository.scenario_exists(scenario_id):
            raise ScenarioConflictError("Scenario with this ID already exists")

        content = _prepare_content(body.scenario)
        user_id = self.access.resolve_user_id(user_id)
        scenario = Scenario(
            scenario_id=scenario_id,
            name_of_scenario=body.name_of_scenario,
            owner_id=user_id,
            annotation=body.description,
        )
        version = ScenarioVersion(
            iid=1,
            content=content,
            author_id=user_id,
            map=body.map,
            map_key=self.maps.save(body.file_) if body.file_ is not None else None,
            preview=body.preview,
        )
        if not self.repository.create(scenario, version):
            raise ScenarioConflictError("Scenario with this ID already exists")
        return scenario_id

    def update_scenario(
        self,
        body: UpdateScenarioRequest,
        *,
        user_id: int,
        idempotency_key: uuid.UUID | None,
    ) -> tuple[int, int]:
        log.info("action=update_scenario scenario_id=%s", body.scenario_id)
        request_hash = None
        if idempotency_key is not None:
            payload = json.dumps(
                body.model_dump(exclude_unset=True),
                sort_keys=True,
                separators=(",", ":"),
            )
            request_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        scenario, role = self.access.require(
            body.scenario_id, user_id, "editor", for_update=True
        )
        if idempotency_key is not None:
            existing = self.repository.get_version_by_key(scenario.id, idempotency_key)
            if existing is not None:
                if (
                    existing.author_id != user_id
                    or existing.request_hash != request_hash
                ):
                    raise ScenarioConflictError(
                        "Idempotency-Key was used for another save"
                    )
                return existing.id, existing.iid

        if (
            body.scenario_name is not None
            and body.scenario_name != scenario.name_of_scenario
            and role != "owner"
        ):
            raise ScenarioPermissionError("Only the owner can rename a scenario")

        previous = self.repository.get_version(scenario.id)
        if previous is None:
            raise MissingScenarioHistoryError("Scenario version history is missing")

        if body.source_version_number is not None:
            source = self.repository.get_version(
                scenario.id, body.source_version_number
            )
            if source is None:
                raise ScenarioNotFoundError("Scenario version not found")
        else:
            if scenario.default_version_id is None:
                raise MissingScenarioHistoryError("Scenario default version is missing")
            source = self.repository.get_version(
                scenario.id, version_id=scenario.default_version_id
            )
            if source is None:
                raise MissingScenarioHistoryError("Scenario default version is missing")
        checked = source if source.id == scenario.default_version_id else previous
        if body.expected_revision is not None and body.expected_revision != checked.iid:
            raise ScenarioConflictError(
                "Scenario was changed in another session; reload before saving"
            )

        incoming_groups = extract_scenario_groups(body.scenario)
        incoming_is_empty = not incoming_groups or all(
            not g.get("path") for g in incoming_groups
        )
        had_existing_content = body.scenario is not None and _has_content(
            source.content
        )
        if incoming_is_empty and had_existing_content and not body.explicit_clear:
            raise ScenarioConflictError(
                f"Scenario '{body.scenario_id}' already has cars/RSUs/"
                f"pedestrians placed, and this save would replace them "
                f"with an empty scene. If that's intentional, resend "
                f"with explicit_clear=true. Otherwise, this save was "
                f"about to silently erase existing content."
            )

        incoming_map = normalize_optional_str(body.map)
        stored_map = normalize_optional_str(source.map)
        map_changed = incoming_map is not None and incoming_map != stored_map
        can_explicitly_clear_for_map_change = body.explicit_clear and incoming_is_empty
        if (
            map_changed
            and had_existing_content
            and not can_explicitly_clear_for_map_change
        ):
            raise ScenarioConflictError(
                "A saved scenario with placed objects cannot change maps. "
                "Choose the new map in the editor to create a new draft."
            )

        map_key = source.map_key if body.file_ is None else self.maps.save(body.file_)
        same_map = not map_changed and map_key == source.map_key
        base = dict(source.content) if isinstance(source.content, dict) else {}
        dropped = not same_map and base.pop("map_offsets", None) is not None
        content = base if dropped else None
        if body.scenario is not None:
            content = _prepare_content(body.scenario, base)
        if not body.save_as_branch and body.scenario_name is not None:
            scenario.name_of_scenario = body.scenario_name
        if not body.save_as_branch and body.annotation is not None:
            scenario.annotation = body.annotation

        iid = previous.iid + 1
        version = ScenarioVersion(
            scenario_id=scenario.id,
            iid=iid,
            previous_version_id=source.id,
            author_id=user_id,
            content=content,
            map=body.map if body.map is not None else source.map,
            map_key=map_key,
            preview=body.preview
            if "preview" in body.model_fields_set
            else source.preview,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        version_id = self.repository.save_version(
            scenario,
            version,
            source_version_id=source.id if content is None else None,
            advance_default=not body.save_as_branch
            and source.id == scenario.default_version_id,
        )
        return version_id, iid

    def delete_scenario(self, scenario_id: str, user_id: int) -> None:
        log.info("action=delete_scenario scenario_id=%s", scenario_id)
        scenario, _ = self.access.require(
            scenario_id, user_id, "owner", for_update=True
        )
        self.repository.archive(scenario)

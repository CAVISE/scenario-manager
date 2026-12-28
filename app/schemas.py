from datetime import datetime
from typing import Any, Literal, Optional, Union

from pydantic import (
    BaseModel,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.chart_schema import ChartDocument

from app.integrations.opencda.config import (
    MAX_OPEN_CDA_CONFIG_LENGTH,
    parse_open_cda_yaml,
    validate_config_object_counts,
)
from app.config_generation.generator import ConfigFileSpec
from app.scenario_format.base import MaxTicks
from app.scenario_format.content import ScenarioContent
from app.scenario_validation import (
    MAX_OPENDRIVE_LEN,
    extract_scenario_groups,
    validate_attack_numbers,
    validate_map_name,
    validate_opendrive,
    validate_optional_text,
    validate_preview,
    validate_scenario_id,
    validate_scenario_name,
)


class MapOffsets(BaseModel):
    x: float = Field(default=0.0, allow_inf_nan=False)
    y: float = Field(default=0.0, allow_inf_nan=False)


class RunRequest(BaseModel):
    """What a run starts from. ScenarioRunPlanner builds it from a saved
    revision with the OpenCDA YAML generated on the backend; clients never send
    it."""

    map: str = Field(default="Town10HD", min_length=1, max_length=128)
    max_ticks: MaxTicks = 1000
    map_offsets: MapOffsets = Field(default_factory=MapOffsets)
    scenario_name: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=4000)
    opencda_config_yaml: str = Field(
        ...,
        min_length=1,
        max_length=MAX_OPEN_CDA_CONFIG_LENGTH,
    )
    scenario: list[dict] = Field(default_factory=list)
    attacks: list[dict] = Field(default_factory=list)
    xodr: Optional[str] = Field(default=None, max_length=MAX_OPENDRIVE_LEN)
    scenario_id: Optional[str] = None

    @field_validator("map", mode="before")
    @classmethod
    def validate_map(cls, value: Any) -> str:
        normalized = str(value or "").strip()
        if not normalized:
            raise ValueError("map cannot be empty")
        normalized = normalized.replace(".xodr", "")
        return validate_map_name(normalized)

    @field_validator("scenario_id", mode="before")
    @classmethod
    def validate_optional_scenario_id(cls, value: Any) -> str | None:
        return validate_scenario_id(value, required=False)

    @field_validator("xodr", mode="before")
    @classmethod
    def validate_xodr(cls, value: Any) -> str | None:
        return validate_opendrive(value)

    @field_validator("scenario")
    @classmethod
    def validate_scenario_list(cls, value: list[dict]) -> list[dict]:
        extract_scenario_groups(value)
        cars = [g for g in value if g.get("vehicle") == "car"]
        if not cars:
            raise ValueError("scenario must include at least one car group")
        has_routable_car = any(
            isinstance(car.get("path"), list)
            and any(
                isinstance(point, dict)
                and isinstance(point.get("points"), list)
                and point["points"]
                for point in car["path"]
            )
            for car in cars
        )
        if not has_routable_car:
            raise ValueError("at least one car must have route points")
        return value

    @field_validator("attacks")
    @classmethod
    def validate_attacks_list(cls, value: list[dict]) -> list[dict]:
        return validate_attack_numbers(value)

    @model_validator(mode="after")
    def validate_open_cda_config(self):
        config = parse_open_cda_yaml(self.opencda_config_yaml)
        validate_config_object_counts(config, self.scenario)
        return self


class SimulationStatusResponse(BaseModel):
    running: bool
    status: str
    error: Optional[str]
    map: Optional[str]
    run_id: Optional[str]
    tick: int = 0
    max_ticks: int = 0
    partial: bool = False


class StopSimulationResponse(BaseModel):
    status: str
    run_id: Optional[str] = None


class LoginRequest(BaseModel):
    login: str = Field(..., min_length=3, max_length=320, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(..., min_length=1, max_length=256)


class CreateUserRequest(LoginRequest):
    password: str = Field(..., min_length=12, max_length=256)
    role: Literal["admin", "operator", "viewer"] = "viewer"


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class CurrentUserResponse(BaseModel):
    login: str
    role: Literal["admin", "operator", "viewer"]
    authentication_enabled: bool


class UserResponse(BaseModel):
    id: int
    login: str
    role: Literal["admin", "operator", "viewer"]
    is_admin: bool
    is_active: bool


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class UpdateUserRequest(BaseModel):
    login: str = Field(..., min_length=3, max_length=320, pattern=r"^[A-Za-z0-9_]+$")
    role: Literal["admin", "operator", "viewer"]


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=12, max_length=256)


class ChangePasswordRequest(ResetPasswordRequest):
    current_password: str = Field(..., min_length=1, max_length=256)


class _CarlaOpenDriveRequest(BaseModel):
    xodr: Optional[str] = Field(
        default=None,
        max_length=MAX_OPENDRIVE_LEN,
        description="CARLA OpenDRIVE for maps whose CARLA file differs from "
        "the editor's (osm-area, strogino); rejected for other maps",
    )

    @field_validator("xodr", mode="before")
    @classmethod
    def validate_xodr(cls, value: Any) -> str | None:
        return validate_opendrive(value)


class SavedScenarioRunRequest(_CarlaOpenDriveRequest):
    """A run of a saved scenario; the backend builds the configs."""

    revision: int = Field(ge=1, description="The revision the user saw")
    max_ticks: Optional[MaxTicks] = None


class ScenarioDraftCheckRequest(_CarlaOpenDriveRequest):
    """The editor's scenario as it would be saved; it is checked, not stored."""

    map: Optional[str] = Field(default=None, max_length=128)
    scenario: Union[dict, list] = Field(
        description="The scenario content, unsaved changes included"
    )


class StartSimulationResponse(BaseModel):
    status: Literal["started", "queued"]
    map: str
    run_id: str


class ScenarioValidationIssue(BaseModel):
    code: str
    message: str
    path: list[str | int] = Field(default_factory=list)
    severity: Literal["error", "warning"] = "error"
    entity_id: Optional[str] = None


class ConfigGeneratorInfo(BaseModel):
    key: str
    title: str
    files: list[ConfigFileSpec]


class ScenarioValidationResponse(BaseModel):
    valid: bool
    issues: list[ScenarioValidationIssue] = Field(default_factory=list)


class SimulationRunResponse(SimulationStatusResponse):
    scenario_id: Optional[str] = None
    scenario_name: Optional[str] = None
    modified_at: Optional[float] = None
    queue_position: Optional[int] = None


class ResultFile(BaseModel):
    filename: str
    url: str
    size_bytes: int = 0
    content_type: Optional[str] = None
    kind: str = "file"
    modified_at: Optional[float] = None


class RunDetailResponse(SimulationRunResponse):
    created_at: Optional[float] = None
    configuration: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[ResultFile] = Field(default_factory=list)
    has_results: bool = False


class ResultsResponse(BaseModel):
    files: list[ResultFile]
    run_id: str
    data: ChartDocument | None = None
    data_error: str | None = None


class ResultRun(BaseModel):
    run_id: str
    files_count: int
    modified_at: float
    outcome: str = "legacy"
    is_demo: bool = False
    tick: Optional[int] = None
    max_ticks: Optional[int] = None
    scenario_name: Optional[str] = None
    scenario_id: Optional[str] = None


class ScenarioSummary(BaseModel):
    id: int
    scenario_id: str
    name: str
    preview: Optional[str]
    annotation: Optional[str]


class ScenarioDetail(BaseModel):
    id: int
    revision: int
    default_version_id: int
    scenario_id: str
    name_of_scenario: str
    scenario_text: Optional[Any]
    preview: Optional[str]
    annotation: Optional[str]
    file_: Optional[str]
    map: Optional[str]
    content: ScenarioContent = Field(
        description="The scenario in storage format 2 with its simulation "
        "settings. Older saves are upgraded and invalid values replaced by "
        "defaults; scenario_text holds the stored JSON as it is."
    )

    @field_serializer("content")
    def _without_unset_fields(self, content: ScenarioContent):
        # No return annotation, so the OpenAPI schema stays ScenarioContent.
        return content.model_dump(mode="json", exclude_none=True)


class ScenarioPage(BaseModel):
    items: list[ScenarioSummary]
    total: int
    offset: int
    limit: int


class ScenarioVersionSummary(BaseModel):
    id: int
    number: int
    author_id: int | None
    previous_version_id: int | None
    created_at: datetime
    map: str | None


class ScenarioVersionDetail(ScenarioVersionSummary):
    content: Any
    editor_content: ScenarioContent
    file_: str | None
    preview: str | None
    latest_revision: int
    default_version_id: int


class ScenarioVersionPage(BaseModel):
    items: list[ScenarioVersionSummary]
    total: int
    offset: int
    limit: int
    latest_revision: int | None
    default_version_id: int | None


class UploadScenarioRequest(BaseModel):
    name_of_scenario: str = Field(..., min_length=1, max_length=200)
    scenario: Optional[Union[dict, list]] = None
    scenario_id: Optional[str] = None
    preview: Optional[str] = None
    description: Optional[str] = None
    file_: Optional[str] = None
    map: Optional[str] = None

    @field_validator("name_of_scenario", mode="before")
    @classmethod
    def validate_name(cls, value: Any) -> str:
        return validate_scenario_name(value)

    @field_validator("scenario_id", mode="before")
    @classmethod
    def validate_optional_id(cls, value: Any) -> str | None:
        return validate_scenario_id(value, required=False)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: Any) -> str | None:
        return validate_optional_text(value, field_name="description", max_len=4000)

    @field_validator("preview", mode="before")
    @classmethod
    def validate_preview_field(cls, value: Any) -> str | None:
        return validate_preview(value)

    @field_validator("file_", mode="before")
    @classmethod
    def validate_file_field(cls, value: Any) -> str | None:
        return validate_opendrive(value)

    @field_validator("map", mode="before")
    @classmethod
    def validate_map_field(cls, value: Any) -> str | None:
        return validate_optional_text(value, field_name="map", max_len=200)

    @field_validator("scenario", mode="before")
    @classmethod
    def validate_scenario_field(cls, value: Any) -> Any:
        extract_scenario_groups(value)
        return value


class UpdateScenarioRequest(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=128)
    expected_revision: int | None = Field(
        default=None,
        ge=1,
        description=(
            "Optional check: the number of the default version when the save "
            "continues it, otherwise of the latest version."
        ),
    )
    source_version_number: int | None = Field(
        default=None,
        ge=1,
        description=(
            "Parent version number for this save. Concurrent saves from the same "
            "parent create separate child versions. Omit expected_revision to "
            "allow branching from an older version."
        ),
    )
    save_as_branch: bool = Field(
        default=False,
        description="Append from the given source without changing the default or shared metadata.",
    )

    scenario_name: Optional[str] = Field(default=None, max_length=200)
    scenario: Optional[Union[dict, list]] = None
    preview: Optional[str] = None
    annotation: Optional[str] = None
    file_: Optional[str] = None
    map: Optional[str] = None

    map_change_confirmed: bool = False

    explicit_clear: bool = False

    @model_validator(mode="after")
    def validate_branch_source(self) -> "UpdateScenarioRequest":
        if self.save_as_branch and self.source_version_number is None:
            raise ValueError("A branch save requires a source version number")
        return self

    @field_validator("scenario_id", mode="before")
    @classmethod
    def validate_required_id(cls, value: Any) -> str:
        result = validate_scenario_id(value, required=True)
        assert result is not None
        return result

    @field_validator("scenario_name", mode="before")
    @classmethod
    def validate_optional_name(cls, value: Any) -> str | None:
        if value is None:
            return None
        return validate_scenario_name(value)

    @field_validator("annotation", mode="before")
    @classmethod
    def validate_annotation(cls, value: Any) -> str | None:
        return validate_optional_text(value, field_name="annotation", max_len=4000)

    @field_validator("preview", mode="before")
    @classmethod
    def validate_preview_field(cls, value: Any) -> str | None:
        return validate_preview(value)

    @field_validator("file_", mode="before")
    @classmethod
    def validate_file_field(cls, value: Any) -> str | None:
        return validate_opendrive(value)

    @field_validator("map", mode="before")
    @classmethod
    def validate_map_field(cls, value: Any) -> str | None:
        return validate_optional_text(value, field_name="map", max_len=200)

    @field_validator("scenario", mode="before")
    @classmethod
    def validate_scenario_field(cls, value: Any) -> Any:
        if value is not None:
            extract_scenario_groups(value)
        return value


class ScenarioMutationResponse(BaseModel):
    status: str
    message: str
    scenario_id: Optional[str] = None
    revision: Optional[int] = None
    warning: Optional[str] = None


class ScenarioVersionMutationResponse(ScenarioMutationResponse):
    version_id: int

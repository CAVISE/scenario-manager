"""What a run of a scenario needs, built on the backend from the saved
revision, or from the editor's unsaved scenario to check it."""

import dataclasses
import hashlib
from dataclasses import dataclass
from typing import Any

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import ConfigGenerator, GenerationError
from app.log_config import get_logger
from app.maps.catalog import MAP_OFFSETS, carla_map_name, has_own_carla_opendrive
from app.repositories.scenario_reader_interface import IScenarioReader
from app.scenario_format.base import EditorMapOffsets
from app.scenario_format.content import (
    ScenarioContent,
    prepare_scenario_blob,
    read_scenario_content,
)
from app.services.scenario_documents import load_scenario

log = get_logger(__name__)

DEFAULT_MAX_TICKS = 2000


class RevisionMismatchError(Exception):
    def __init__(self, current: int):
        super().__init__(f"The scenario is at revision {current}; reload it first")


class RunPlanError(ValueError):
    """The saved scenario cannot be run as requested; the message is for the user."""

    def __init__(self, message: str, *, code: str = "run.invalid"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class RunPlan:
    scenario_id: str | None
    scenario_name: str
    map: str
    max_ticks: int
    opencda_config_yaml: str
    scenario: list[dict[str, Any]]
    attacks: list[dict[str, Any]]
    map_offsets: dict[str, float]
    xodr: str | None

    def as_request(self) -> dict[str, Any]:
        """The fields of the RunRequest the run starts from."""
        return dataclasses.asdict(self)


class ScenarioRunPlanner:
    def __init__(self, reader: IScenarioReader, opencda: ConfigGenerator):
        self._reader = reader
        self._opencda = opencda

    def plan(
        self,
        scenario_id: str,
        revision: int,
        *,
        max_ticks: int | None = None,
        carla_opendrive: str | None = None,
    ) -> RunPlan:
        """The run of the given saved revision."""
        loaded = load_scenario(self._reader, scenario_id, with_opendrive=True)
        if loaded.stored.revision != revision:
            raise RevisionMismatchError(loaded.stored.revision)
        return self._plan(
            loaded.content,
            loaded.document,
            scenario_id=scenario_id,
            scenario_name=loaded.stored.name,
            opendrive=loaded.stored.opendrive,
            max_ticks=max_ticks,
            carla_opendrive=carla_opendrive,
        )

    def plan_draft(
        self,
        scenario: dict[str, Any] | list[Any],
        map_name: str | None,
        *,
        carla_opendrive: str | None = None,
    ) -> RunPlan:
        """The run an unsaved scenario would get, to check it; nothing is
        stored. Raises pydantic.ValidationError when a save would."""
        content = read_scenario_content(prepare_scenario_blob(scenario))
        return self._plan(
            content,
            ScenarioDocument.from_content(content, map_name=map_name),
            scenario_id=None,
            scenario_name="",
            opendrive=None,
            max_ticks=None,
            carla_opendrive=carla_opendrive,
        )

    def _plan(
        self,
        content: ScenarioContent,
        document: ScenarioDocument,
        *,
        scenario_id: str | None,
        scenario_name: str,
        opendrive: str | None,
        max_ticks: int | None,
        carla_opendrive: str | None,
    ) -> RunPlan:
        try:
            (config,) = self._opencda.generate(document)
        except GenerationError as exc:
            raise RunPlanError(str(exc), code=exc.code) from exc
        carla_map = carla_map_name(document.map)
        # load_scenario filled it in for a saved scenario; a draft brings its own.
        offsets = document.map_offsets
        return RunPlan(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            map=carla_map,
            max_ticks=max_ticks or document.settings.max_ticks or DEFAULT_MAX_TICKS,
            opencda_config_yaml=config.content,
            scenario=[
                group.model_dump(mode="json", exclude_none=True)
                for group in content.scenario_text
            ],
            attacks=document.settings.attacks,
            map_offsets=_carla_offsets(offsets, carla_map),
            xodr=_carla_opendrive(document.map, opendrive, carla_opendrive),
        )


def _carla_offsets(
    offsets: EditorMapOffsets | None, carla_map: str
) -> dict[str, float]:
    """Editor → CARLA shift as the editor sends it ({x: x_offs, y: -y_offs});
    without editor offsets, the runner's table of standard maps."""
    if offsets is not None:
        return {"x": offsets.x, "y": -offsets.y}
    x, y = MAP_OFFSETS.get(carla_map, (0.0, 0.0))
    return {"x": x, "y": y}


def _carla_opendrive(
    editor_map: str, saved: str | None, sent: str | None
) -> str | None:
    """The OpenDRIVE CARLA loads: the sent one for maps whose CARLA file differs
    from the editor's, else the saved editor map, else none (load by name)."""
    if has_own_carla_opendrive(editor_map):
        if not sent:
            raise RunPlanError(
                f"Map {editor_map} needs its CARLA OpenDRIVE sent with the run",
                code="run.xodr_required",
            )
        log.info(
            "Run uses a sent OpenDRIVE for %s (sha256 %s)",
            editor_map,
            hashlib.sha256(sent.encode("utf-8", "surrogatepass")).hexdigest(),
        )
        return sent
    if sent:
        raise RunPlanError(
            f"Map {editor_map} runs on its saved OpenDRIVE; do not send another",
            code="run.xodr_unexpected",
        )
    return saved or None

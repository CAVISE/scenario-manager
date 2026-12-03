"""What a run of a saved scenario needs, built on the backend.

Replaces the run payload the editor assembles today (simulationHandlers.ts):
the OpenCDA config is generated from the saved revision instead of being sent.
"""

import dataclasses
import hashlib
from dataclasses import dataclass
from typing import Any

from app.config_generation.generator import ConfigGenerator, GenerationError
from app.config_generation.text import NumberOutOfRangeError
from app.log_config import get_logger
from app.maps.catalog import MAP_OFFSETS, carla_map_name, has_own_carla_opendrive
from app.maps.opendrive import OpenDriveError, editor_map_offsets
from app.repositories.scenario_reader_interface import IScenarioReader
from app.scenario_format.content import EditorMapOffsets
from app.services.scenario_documents import load_scenario

log = get_logger(__name__)

DEFAULT_MAX_TICKS = 2000


class RunPlanError(ValueError):
    """The saved scenario cannot be run as requested; the message is for the user."""

    def __init__(self, message: str, *, code: str = "run.invalid"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class RunPlan:
    scenario_id: str
    scenario_revision: int
    scenario_name: str
    map: str
    max_ticks: int
    opencda_config_yaml: str
    scenario: list[dict[str, Any]]
    attacks: list[dict[str, Any]]
    map_offsets: dict[str, float]
    xodr: str | None

    def as_request(self) -> dict[str, Any]:
        """The body of the existing run endpoint (StartSimulationRequest)."""
        request = dataclasses.asdict(self)
        del request["scenario_revision"]  # recorded by the backend, not sent
        return request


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
        loaded = load_scenario(self._reader, scenario_id, revision, with_opendrive=True)
        document = loaded.document
        try:
            (config,) = self._opencda.generate(document)
        except GenerationError as exc:
            raise RunPlanError(str(exc), code=exc.code) from exc
        except NumberOutOfRangeError as exc:
            raise RunPlanError(str(exc), code="run.number_out_of_range") from exc
        opendrive = loaded.stored.opendrive
        carla_map = carla_map_name(document.map)
        offsets = document.map_offsets or _offsets_from(opendrive, scenario_id)
        return RunPlan(
            scenario_id=scenario_id,
            scenario_revision=loaded.stored.revision,
            scenario_name=loaded.stored.name,
            map=carla_map,
            max_ticks=max_ticks or document.settings.max_ticks or DEFAULT_MAX_TICKS,
            opencda_config_yaml=config.content,
            scenario=[
                group.model_dump(mode="json", exclude_none=True)
                for group in loaded.content.scenario_text
            ],
            attacks=document.settings.attacks,
            map_offsets=_carla_offsets(offsets, carla_map),
            xodr=_carla_opendrive(document.map, opendrive, carla_opendrive),
        )


def _offsets_from(opendrive: str | None, scenario_id: str) -> EditorMapOffsets | None:
    """For scenarios saved without the editor's offsets."""
    if not opendrive:
        return None
    try:
        return editor_map_offsets(opendrive)
    except OpenDriveError:
        log.warning("Cannot read the OpenDRIVE of %s", scenario_id)
        return None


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

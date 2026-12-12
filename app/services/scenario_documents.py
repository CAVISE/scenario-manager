"""Loading a saved scenario revision as generator input."""

from dataclasses import dataclass

from app.config_generation.document import ScenarioDocument
from app.log_config import get_logger
from app.maps.opendrive import OpenDriveError, editor_map_offsets
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario
from app.scenario_format.base import EditorMapOffsets
from app.scenario_format.content import (
    ScenarioContent,
    read_scenario_content,
)

log = get_logger(__name__)


class ScenarioNotFoundError(Exception):
    pass


class RevisionMismatchError(Exception):
    def __init__(self, current: int):
        super().__init__(f"The scenario is at revision {current}; reload it first")
        self.current = current


@dataclass(frozen=True)
class LoadedScenario:
    stored: StoredScenario
    content: ScenarioContent
    document: ScenarioDocument


def load_scenario(
    reader: IScenarioReader,
    scenario_id: str,
    revision: int | None = None,
    *,
    with_opendrive: bool = False,
) -> LoadedScenario:
    """The scenario as saved; `revision`, when given, must be the current one.
    `with_opendrive` also fills in the document's OpenDRIVE and map offsets."""
    stored = reader.get(scenario_id, with_opendrive=with_opendrive)
    if stored is None:
        raise ScenarioNotFoundError(f"Scenario '{scenario_id}' not found")
    if revision is not None and revision != stored.revision:
        raise RevisionMismatchError(stored.revision)
    content = read_scenario_content(stored.blob)
    document = ScenarioDocument.from_content(content, map_name=stored.map)
    if with_opendrive:
        offsets = editor_map_offsets_of(document, stored.opendrive)
        document = document.model_copy(
            update={"opendrive": stored.opendrive, "map_offsets": offsets}
        )
    return LoadedScenario(stored, content, document)


def editor_map_offsets_of(
    document: ScenarioDocument, opendrive: str | None
) -> EditorMapOffsets | None:
    """The editor's map offsets: saved with the scenario, else computed from
    its OpenDRIVE, else unknown."""
    if document.map_offsets is not None:
        return document.map_offsets
    if not opendrive:
        return None
    try:
        return editor_map_offsets(opendrive)
    except OpenDriveError:
        log.warning("Cannot read the OpenDRIVE of a saved scenario")
        return None

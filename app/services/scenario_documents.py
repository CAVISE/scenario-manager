"""Loading a saved scenario revision as generator input."""

from dataclasses import dataclass

from app.config_generation.document import ScenarioDocument
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario
from app.scenario_format.content import ScenarioContent, read_scenario_content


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
    """The scenario as saved; `revision`, when given, must be the current one."""
    stored = reader.get(scenario_id, with_opendrive=with_opendrive)
    if stored is None:
        raise ScenarioNotFoundError(f"Scenario '{scenario_id}' not found")
    if revision is not None and revision != stored.revision:
        raise RevisionMismatchError(stored.revision)
    content = read_scenario_content(stored.blob)
    document = ScenarioDocument.from_content(content, map_name=stored.map)
    return LoadedScenario(stored, content, document)

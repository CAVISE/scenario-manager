from sqlalchemy import select
from sqlalchemy.orm import Session

from app.maps.files import MapFiles
from app.models import Scenario, ScenarioVersion
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario


class ScenarioReader(IScenarioReader):
    def __init__(self, session: Session, maps: MapFiles):
        self._session = session
        self._maps = maps

    def get(
        self,
        scenario_id: str,
        *,
        revision: int | None = None,
        with_opendrive: bool = False,
    ) -> StoredScenario | None:
        row = self._session.execute(
            select(
                ScenarioVersion.iid,
                Scenario.name_of_scenario,
                ScenarioVersion.map,
                ScenarioVersion.content,
                ScenarioVersion.map_key,
            )
            .join(ScenarioVersion, ScenarioVersion.scenario_id == Scenario.id)
            .where(
                Scenario.scenario_id == scenario_id,
                Scenario.is_archived.is_(False),
                ScenarioVersion.id == Scenario.default_version_id
                if revision is None
                else ScenarioVersion.iid == revision,
            )
        ).one_or_none()
        if row is None:
            return None
        return StoredScenario(
            revision=row.iid,
            name=row.name_of_scenario,
            map=row.map,
            blob=row.content,
            opendrive=self._maps.read(row.map_key) if with_opendrive else None,
            map_key=row.map_key,
        )

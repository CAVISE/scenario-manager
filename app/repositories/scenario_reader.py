from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.maps.files import MapFiles
from app.models import Scenario
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario
from app.scenario_format.content import parse_stored_blob


class ScenarioReader(IScenarioReader):
    def __init__(self, session: Session, maps: MapFiles):
        self._session = session
        self._maps = maps

    def get(
        self, scenario_id: str, *, with_opendrive: bool = False
    ) -> StoredScenario | None:
        columns: list[Any] = [
            Scenario.revision,
            Scenario.name_of_scenario,
            Scenario.map,
            Scenario.scenario_text,
        ]
        if with_opendrive:
            columns.append(Scenario.map_sha256)
        row = self._session.execute(
            select(*columns).where(Scenario.scenario_id == scenario_id)
        ).one_or_none()
        if row is None:
            return None
        return StoredScenario(
            revision=row.revision,
            name=row.name_of_scenario,
            map=row.map,
            blob=parse_stored_blob(row.scenario_text),
            opendrive=self._maps.read(row.map_sha256)
            if with_opendrive and row.map_sha256
            else None,
        )

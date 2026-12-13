from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Scenario
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario
from app.scenario_format.content import parse_stored_blob


class ScenarioReader(IScenarioReader):
    def __init__(self, session: Session):
        self._session = session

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
            columns.append(Scenario.file_)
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
            opendrive=row.file_ if with_opendrive else None,
        )

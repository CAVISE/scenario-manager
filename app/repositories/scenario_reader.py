import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Scenario
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario


class ScenarioReader(IScenarioReader):
    def __init__(self, session: Session):
        self._session = session

    def get(
        self, scenario_id: str, *, with_opendrive: bool = False
    ) -> StoredScenario | None:
        columns: list[Any] = [
            Scenario.scenario_id,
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
            scenario_id=row.scenario_id,
            revision=row.revision,
            name=row.name_of_scenario,
            map=row.map,
            blob=_parse(row.scenario_text),
            opendrive=row.file_ if with_opendrive else None,
        )


def _parse(text: str | None) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None

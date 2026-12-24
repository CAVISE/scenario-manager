from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Scenario, ScenarioVersion
from app.repositories.scenario_reader_interface import IScenarioReader, StoredScenario


class ScenarioReader(IScenarioReader):
    def __init__(self, session: Session):
        self._session = session

    def get(
        self,
        scenario_id: str,
        *,
        revision: int | None = None,
        with_opendrive: bool = False,
    ) -> StoredScenario | None:
        columns: list[Any] = [
            ScenarioVersion.iid,
            Scenario.name_of_scenario,
            ScenarioVersion.map,
            ScenarioVersion.content,
        ]
        if with_opendrive:
            columns.append(ScenarioVersion.file_)
        version = (
            ScenarioVersion.id == Scenario.default_version_id
            if revision is None
            else (ScenarioVersion.scenario_id == Scenario.id)
            & (ScenarioVersion.iid == revision)
        )
        row = self._session.execute(
            select(*columns)
            .join(ScenarioVersion, version)
            .where(Scenario.scenario_id == scenario_id, Scenario.is_archived.is_(False))
        ).one_or_none()
        if row is None:
            return None
        return StoredScenario(
            revision=row.iid,
            name=row.name_of_scenario,
            map=row.map,
            blob=row.content,
            opendrive=row.file_ if with_opendrive else None,
        )

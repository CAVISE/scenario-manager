from sqlalchemy import null, select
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
        row = self._session.execute(
            select(
                ScenarioVersion.iid,
                Scenario.name_of_scenario,
                ScenarioVersion.map,
                ScenarioVersion.content,
                ScenarioVersion.file_ if with_opendrive else null(),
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
        return StoredScenario(*row) if row else None

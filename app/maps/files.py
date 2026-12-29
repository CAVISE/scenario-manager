import hashlib

import obstore
from obstore.store import LocalStore, S3Store
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ScenarioVersion, SimulationRun
from app.services.simulation.contracts import RunStatus

ACTIVE_RUNS = (RunStatus.QUEUED, RunStatus.RUNNING, RunStatus.STOPPING)


class MapFiles:
    def __init__(self, store: LocalStore | S3Store) -> None:
        self._store = store

    def save(self, opendrive: str) -> str:
        data = opendrive.encode()
        key = f"maps/{hashlib.sha256(data).hexdigest()}.xodr"
        try:
            obstore.head(self._store, key)
        except FileNotFoundError:
            obstore.put(self._store, key, data)
        return key

    def read(self, key: str | None) -> str | None:
        return bytes(obstore.get(self._store, key).bytes()).decode() if key else None

    def catalog_map(self, name: str) -> str:
        key = f"assets/maps/{name}.xodr"
        obstore.head(self._store, key)
        return key

    def delete_unused(self, session: Session) -> None:
        versions = session.scalars(select(ScenarioVersion.map_key))
        runs = session.scalars(
            select(SimulationRun.map_key).where(SimulationRun.status.in_(ACTIVE_RUNS))
        )
        used = {*versions, *runs}
        stored = [item["path"] for item in obstore.list(self._store, "maps/").collect()]
        obstore.delete(self._store, [key for key in stored if key not in used])

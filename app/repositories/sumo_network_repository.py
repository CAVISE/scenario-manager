from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import SumoNetwork
from app.repositories.sumo_network_repository_interface import ISumoNetworkRepository


class SumoNetworkRepository(ISumoNetworkRepository):
    def __init__(self, session: Session):
        self._session = session

    def exists(self, sha256: str) -> bool:
        query = select(SumoNetwork.sha256).where(SumoNetwork.sha256 == sha256)
        return self._session.scalar(query) is not None

    def get(self, sha256: str) -> str | None:
        query = select(SumoNetwork.content).where(SumoNetwork.sha256 == sha256)
        return self._session.scalar(query)

    def add(self, sha256: str, content: str) -> None:
        if self.exists(sha256):
            return
        self._session.add(SumoNetwork(sha256=sha256, content=content))
        try:
            self._session.commit()
        except IntegrityError:
            # Uploaded at the same time by someone else; the content is equal.
            self._session.rollback()

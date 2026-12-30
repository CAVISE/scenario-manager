from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from app.models import Scenario, ScenarioAccess, ScenarioVersion


class IScenarioRepository(ABC):
    @abstractmethod
    def list_scenarios(
        self, user_id: int, offset: int, limit: int
    ) -> tuple[Sequence[Mapping[str, Any]], int]:
        pass

    @abstractmethod
    def get_scenario_detail(self, scenario_id: str) -> Mapping[str, Any] | None:
        pass

    @abstractmethod
    def list_versions(
        self, scenario_id: str, offset: int, limit: int
    ) -> tuple[Sequence[Mapping[str, Any]], int, int | None, int | None] | None:
        pass

    @abstractmethod
    def get_version_detail(
        self, scenario_id: str, number: int
    ) -> Mapping[str, Any] | None:
        pass

    @abstractmethod
    def scenario_exists(self, scenario_id: str | None) -> bool:
        pass

    @abstractmethod
    def ensure_development_user_id(self) -> int:
        pass

    @abstractmethod
    def create(self, scenario: Scenario, version: ScenarioVersion) -> bool:
        pass

    @abstractmethod
    def get_active(
        self, scenario_id: str, *, for_update: bool = False
    ) -> Scenario | None:
        pass

    @abstractmethod
    def get_version_by_key(
        self, scenario_id: int, idempotency_key: UUID
    ) -> ScenarioVersion | None:
        pass

    @abstractmethod
    def get_version(
        self,
        scenario_id: int,
        number: int | None = None,
        *,
        version_id: int | None = None,
    ) -> ScenarioVersion | None:
        pass

    @abstractmethod
    def save_version(
        self,
        scenario: Scenario,
        version: ScenarioVersion,
        *,
        source_version_id: int | None = None,
        advance_default: bool = False,
    ) -> int:
        pass

    @abstractmethod
    def set_default_version(self, scenario: Scenario, number: int) -> bool:
        pass

    @abstractmethod
    def archive(self, scenario: Scenario) -> None:
        pass

    @abstractmethod
    def get_access(self, scenario_id: int, user_id: int) -> ScenarioAccess | None:
        pass

    @abstractmethod
    def list_access(self, scenario_id: int) -> Sequence[tuple[ScenarioAccess, str]]:
        pass

    @abstractmethod
    def save_access(self, access: ScenarioAccess) -> None:
        pass

    @abstractmethod
    def delete_access(self, access: ScenarioAccess) -> None:
        pass

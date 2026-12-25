from app.models import Scenario, ScenarioAccess
from app.repositories.scenario_repository_interface import IScenarioRepository
from app.repositories.user_repository_interface import IUserRepository
from app.schemas import (
    ScenarioAccessCreate,
    ScenarioAccessUpdate,
    ScenarioParticipant,
    ScenarioRole,
)
from app.security import normalize_login


class ScenarioNotFoundError(Exception):
    pass


class ScenarioPermissionError(Exception):
    pass


class ScenarioConflictError(Exception):
    pass


class ScenarioAccessService:
    def __init__(self, repository: IScenarioRepository, users: IUserRepository):
        self.repository = repository
        self.users = users

    def resolve_user_id(self, user_id: int | None) -> int:
        if user_id is None:
            return self.repository.ensure_development_user_id()
        return user_id

    def require(
        self,
        scenario_id: str,
        user_id: int,
        minimum: ScenarioRole = "reader",
        *,
        for_update: bool = False,
    ) -> tuple[Scenario, ScenarioRole]:
        scenario = self.repository.get_active(scenario_id, for_update=for_update)
        if scenario is None:
            raise ScenarioNotFoundError("Scenario not found")
        if scenario.owner_id == user_id:
            return scenario, "owner"
        access = self.repository.get_access(scenario.id, user_id)
        if access is None:
            raise ScenarioNotFoundError("Scenario not found")
        if minimum == "owner" or (minimum == "editor" and access.role != "editor"):
            raise ScenarioPermissionError("Insufficient scenario permissions")
        return scenario, access.role

    def list_participants(
        self, scenario_id: str, user_id: int
    ) -> list[ScenarioParticipant]:
        scenario, _ = self.require(scenario_id, user_id, "owner")
        return [
            ScenarioParticipant(user_id=access.user_id, login=login, role=access.role)
            for access, login in self.repository.list_access(scenario.id)
        ]

    def grant(
        self, scenario_id: str, user_id: int, body: ScenarioAccessCreate
    ) -> ScenarioParticipant:
        scenario, _ = self.require(scenario_id, user_id, "owner", for_update=True)
        user = self.users.get_by_login(normalize_login(body.login))
        if user is None or not user.is_active:
            raise ScenarioNotFoundError("Active user not found")
        if user.id == scenario.owner_id:
            raise ScenarioConflictError("The owner already has full access")
        if self.repository.get_access(scenario.id, user.id) is not None:
            raise ScenarioConflictError("User already has scenario access")
        self.repository.save_access(
            ScenarioAccess(scenario_id=scenario.id, user_id=user.id, role=body.role)
        )
        return ScenarioParticipant(user_id=user.id, login=user.login, role=body.role)

    def _participant(
        self, scenario_id: str, user_id: int, participant_id: int
    ) -> ScenarioAccess:
        scenario, _ = self.require(scenario_id, user_id, "owner", for_update=True)
        access = self.repository.get_access(scenario.id, participant_id)
        if access is None:
            raise ScenarioNotFoundError("Scenario participant not found")
        return access

    def update(
        self,
        scenario_id: str,
        user_id: int,
        participant_id: int,
        body: ScenarioAccessUpdate,
    ) -> None:
        access = self._participant(scenario_id, user_id, participant_id)
        access.role = body.role
        self.repository.save_access(access)

    def revoke(self, scenario_id: str, user_id: int, participant_id: int) -> None:
        self.repository.delete_access(
            self._participant(scenario_id, user_id, participant_id)
        )

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_session
from app.repositories.scenario_repository import ScenarioRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.scenario_access_service import ScenarioAccessService
from app.services.scenario_service import ScenarioService
from app.services.user_service import UserService


def get_auth_service(
    session: Session = Depends(get_session),
) -> AuthService:
    repository = UserRepository(session)
    return AuthService(repository)


def get_user_service(
    session: Session = Depends(get_session),
) -> UserService:
    repository = UserRepository(session)
    return UserService(repository)


def get_scenario_access_service(
    session: Session = Depends(get_session),
) -> ScenarioAccessService:
    return ScenarioAccessService(ScenarioRepository(session), UserRepository(session))


def get_scenario_service(
    session: Session = Depends(get_session),
    access: ScenarioAccessService = Depends(get_scenario_access_service),
) -> ScenarioService:
    return ScenarioService(ScenarioRepository(session), access)

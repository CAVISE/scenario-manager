from fastapi import Depends
from sqlalchemy.orm import Session

from app.config_generation.catalog import default_generators
from app.database import get_session
from app.maps.files import MapFiles
from app.repositories.scenario_reader import ScenarioReader
from app.repositories.scenario_repository import ScenarioRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.scenario_access_service import ScenarioAccessService
from app.services.scenario_config_service import ScenarioConfigService
from app.services.scenario_run_planner import ScenarioRunPlanner
from app.services.scenario_service import ScenarioService
from app.services.user_service import UserService
from app.storage import get_store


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
    return ScenarioService(ScenarioRepository(session), access, MapFiles(get_store()))


def get_scenario_config_service(
    session: Session = Depends(get_session),
) -> ScenarioConfigService:
    reader = ScenarioReader(session, MapFiles(get_store()))
    return ScenarioConfigService(reader, default_generators())


def get_scenario_run_planner(
    session: Session = Depends(get_session),
) -> ScenarioRunPlanner:
    maps = MapFiles(get_store())
    return ScenarioRunPlanner(
        ScenarioReader(session, maps), default_generators()["opencda"], maps
    )

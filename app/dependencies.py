from fastapi import Depends
from sqlalchemy.orm import Session

from app.config_generation.catalog import default_generators
from app.config_generation.generators.opencda.generator import OpenCdaGenerator
from app.database import get_session
from app.repositories.scenario_reader import ScenarioReader
from app.repositories.sumo_network_repository import SumoNetworkRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.scenario_config_service import ScenarioConfigService
from app.services.scenario_run_planner import ScenarioRunPlanner
from app.services.sumo_network_service import SumoNetworkService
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


def get_scenario_config_service(
    session: Session = Depends(get_session),
) -> ScenarioConfigService:
    return ScenarioConfigService(
        ScenarioReader(session), default_generators(), SumoNetworkRepository(session)
    )


def get_scenario_run_planner(
    session: Session = Depends(get_session),
) -> ScenarioRunPlanner:
    return ScenarioRunPlanner(ScenarioReader(session), OpenCdaGenerator())


def get_sumo_network_service(
    session: Session = Depends(get_session),
) -> SumoNetworkService:
    return SumoNetworkService(SumoNetworkRepository(session))

from app.routers.auth import router as auth_router
from app.routers.scenario_configs import router as scenario_configs_router
from app.routers.scenarios import router as scenarios_router
from app.routers.simulation import router as simulation_router
from app.routers.simulation_settings import router as simulation_settings_router
from app.routers.sumo_networks import router as sumo_networks_router

__all__ = [
    "auth_router",
    "scenario_configs_router",
    "scenarios_router",
    "simulation_router",
    "simulation_settings_router",
    "sumo_networks_router",
]

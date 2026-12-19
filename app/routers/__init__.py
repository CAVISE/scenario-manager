from app.routers.assets import router as assets_router
from app.routers.auth import router as auth_router
from app.routers.scenario_configs import router as scenario_configs_router
from app.routers.scenarios import router as scenarios_router
from app.routers.simulation import router as simulation_router

__all__ = [
    "assets_router",
    "auth_router",
    "scenario_configs_router",
    "scenarios_router",
    "simulation_router",
]

from fastapi import APIRouter, Depends

from app.auth import require_roles
from app.scenario_format.settings import SimulationSettings

router = APIRouter(
    tags=["scenarios"],
    dependencies=[Depends(require_roles("admin", "operator", "viewer"))],
)


@router.get("/v1/simulation-settings/defaults", response_model=SimulationSettings)
def get_default_simulation_settings():
    """The settings a new scenario starts with."""
    return SimulationSettings()

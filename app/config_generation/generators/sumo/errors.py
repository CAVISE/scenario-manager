from app.config_generation.generator import GenerationError
from app.scenario_format.entities import Car

NETWORK_MISSING = "sumo.network_missing"
NETWORK_INVALID = "sumo.network_invalid"
MAP_OFFSETS_MISSING = "sumo.map_offsets_missing"
NETWORK_BUILD_FAILED = "sumo.network_build_failed"
VEHICLE_INVALID = "sumo.vehicle_invalid"


def network_error(message: str) -> GenerationError:
    return GenerationError(message, code=NETWORK_INVALID)


def vehicle_error(message: str) -> GenerationError:
    return GenerationError(message, code=VEHICLE_INVALID)


def vehicle_label(car: Car, index: int) -> str:
    """`car.opencda_name || car.id`; stored cars may lack an id."""
    return car.opencda_name or car.id or f"sumo{index}"

"""A vehicle's SUMO overrides checked against the network
(validateVehicleNetworkSettings, assertManualDepartureMatches)."""

import math
import re
from collections.abc import Sequence

from app.config_generation.generators.sumo.anchors import RouteAnchor
from app.config_generation.generators.sumo.errors import vehicle_error
from app.config_generation.generators.sumo.js import js_trim
from app.config_generation.generators.sumo.network import Lane, SumoNetwork
from app.config_generation.text import js_fixed, js_number
from app.scenario_format.entities import Car, SumoStop

DEPART_LANE_KEYWORDS = frozenset(
    {"allowed", "best", "best_prob", "first", "free", "random"}
)
_LANE_INDEX = re.compile(r"[0-9]+")


def check_vehicle_settings(
    network: SumoNetwork, car: Car, label: str, edges: Sequence[str]
) -> None:
    if not edges:
        return
    depart_lane = _depart_lane(network, car, label, edges[0])
    _check_depart_pos(network, car, label, edges[0], depart_lane)
    if car.sumo_stop is not None:
        _check_stop(network, car, label, edges, car.sumo_stop)


def assert_manual_departure_matches(
    car: Car, label: str, edges: Sequence[str], depart: RouteAnchor | None
) -> None:
    if depart is not None:
        return
    if js_trim(car.sumo_depart_lane or "") and car.sumo_depart_pos is not None:
        return
    raise vehicle_error(
        f"Vehicle {label}: its scene spawn is not on the first manual SUMO edge"
        f' {edges[0]}. Clear "Route edges" to build the route from scene points,'
        " or select a matching first edge and set Depart lane/Depart pos."
    )


def _depart_lane(
    network: SumoNetwork, car: Car, label: str, first_edge: str
) -> Lane | None:
    value = js_trim(car.sumo_depart_lane or "")
    if not value:
        return None
    if not _LANE_INDEX.fullmatch(value):
        if value not in DEPART_LANE_KEYWORDS:
            raise vehicle_error(
                f'Vehicle {label}: unsupported SUMO departLane "{value}"'
            )
        return None
    index = float(value)
    lane = next(
        (
            lane
            for lane in network.lanes
            if lane.edge_id == first_edge and lane.index == index
        ),
        None,
    )
    if lane is None or not lane.is_driving:
        raise vehicle_error(
            f"Vehicle {label}: departLane {value} is not a passenger driving lane"
            f" on edge {first_edge}"
        )
    return lane


def _check_depart_pos(
    network: SumoNetwork,
    car: Car,
    label: str,
    first_edge: str,
    depart_lane: Lane | None,
) -> None:
    position = car.sumo_depart_pos
    if position is None:
        return
    if not math.isfinite(position) or position < 0:
        raise vehicle_error(f"Vehicle {label}: departPos must be a non-negative number")
    length = (
        depart_lane.length
        if depart_lane is not None
        else network.edge_lengths.get(first_edge)
    )
    if length is not None and position >= length:
        raise vehicle_error(
            f"Vehicle {label}: departPos {js_number(position)} is outside edge"
            f" {first_edge} (length {js_fixed(length, 2)})"
        )


def _check_stop(
    network: SumoNetwork,
    car: Car,
    label: str,
    edges: Sequence[str],
    stop: SumoStop,
) -> None:
    lane_id = js_trim(stop.lane)
    if not lane_id:
        raise vehicle_error(
            f"Vehicle {label}: Static stop is enabled but its Lane field is empty"
        )
    lane = next((lane for lane in network.lanes if lane.id == lane_id), None)
    if lane is None or not lane.is_driving:
        raise vehicle_error(
            f'Vehicle {label}: stop lane "{lane_id}" is not a passenger driving lane'
        )
    if lane.edge_id not in edges:
        raise vehicle_error(
            f'Vehicle {label}: stop lane "{lane_id}" is not part of its route'
        )
    if not _stop_fits(stop, lane.length):
        raise vehicle_error(
            f"Vehicle {label}: stop positions must satisfy"
            f" 0 <= startPos < endPos <= {js_fixed(lane.length, 2)}"
        )
    if not math.isfinite(stop.duration) or stop.duration < 0:
        raise vehicle_error(
            f"Vehicle {label}: stop duration must be a non-negative number"
        )
    departs_at = car.sumo_depart_pos
    if (
        lane.edge_id == edges[0]
        and edges.count(edges[0]) == 1
        and departs_at is not None
        and stop.endPos <= departs_at
    ):
        raise vehicle_error(
            f"Vehicle {label}: stop on {lane_id} is behind departPos"
            f" {js_number(departs_at)}"
        )


def _stop_fits(stop: SumoStop, lane_length: float) -> bool:
    start, end = stop.startPos, stop.endPos
    if not (math.isfinite(start) and math.isfinite(end)):
        return False
    return 0 <= start < end <= lane_length

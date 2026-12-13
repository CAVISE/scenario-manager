"""A vehicle's SUMO overrides checked against the network."""

import re
from collections.abc import Sequence

from app.config_generation.generators.sumo.errors import vehicle_error
from app.config_generation.generators.sumo.network import SumoNetwork
from app.scenario_format.entities import Car, SumoStop

DEPART_LANE_KEYWORDS = frozenset(
    {"allowed", "best", "best_prob", "first", "free", "random"}
)
_LANE_INDEX = re.compile(r"[0-9]+")


def check_manual_edges(network: SumoNetwork, label: str, edges: list[str]) -> None:
    for edge in edges:
        if edge not in network.edge_lengths:
            raise vehicle_error(
                f'Vehicle {label}: route edge "{edge}" is not a passenger edge'
                " of the SUMO network"
            )
    for edge, following in zip(edges, edges[1:]):
        if following not in network.successors[edge]:
            raise vehicle_error(
                f"Vehicle {label}: route edges {edge} and {following} are not connected"
            )


def check_vehicle_settings(
    network: SumoNetwork, car: Car, label: str, edges: Sequence[str]
) -> None:
    _check_depart_lane(network, car, label, edges[0])
    _check_depart_pos(network, car, label, edges[0])
    if car.sumo_stop is not None:
        _check_stop(network, car, label, edges, car.sumo_stop)


def assert_manual_departure_matches(car: Car, label: str, edges: Sequence[str]) -> None:
    """A manual route that does not start at the scene spawn needs its
    departure set by hand."""
    if car.sumo_depart_lane and car.sumo_depart_pos is not None:
        return
    raise vehicle_error(
        f"Vehicle {label}: its scene spawn is not on the first manual SUMO edge"
        f' {edges[0]}. Clear "Route edges" to build the route from scene points,'
        " or select a matching first edge and set Depart lane/Depart pos."
    )


def _check_depart_lane(
    network: SumoNetwork, car: Car, label: str, first_edge: str
) -> None:
    value = car.sumo_depart_lane
    if not value or value in DEPART_LANE_KEYWORDS:
        return
    if not _LANE_INDEX.fullmatch(value):
        raise vehicle_error(f'Vehicle {label}: unsupported SUMO departLane "{value}"')
    if not any(
        lane.edge_id == first_edge and lane.index == int(value)
        for lane in network.lanes
    ):
        raise vehicle_error(
            f"Vehicle {label}: departLane {value} is not a passenger driving lane"
            f" on edge {first_edge}"
        )


def _check_depart_pos(
    network: SumoNetwork, car: Car, label: str, first_edge: str
) -> None:
    position = car.sumo_depart_pos
    if position is None:
        return
    if position < 0:
        raise vehicle_error(f"Vehicle {label}: departPos must be a non-negative number")
    length = network.edge_lengths[first_edge]  # every lane of an edge has it
    if position >= length:
        raise vehicle_error(
            f"Vehicle {label}: departPos {position} is outside edge"
            f" {first_edge} (length {length:.2f})"
        )


def _check_stop(
    network: SumoNetwork,
    car: Car,
    label: str,
    edges: Sequence[str],
    stop: SumoStop,
) -> None:
    if not stop.lane:
        raise vehicle_error(
            f"Vehicle {label}: Static stop is enabled but its Lane field is empty"
        )
    lane = next((lane for lane in network.lanes if lane.id == stop.lane), None)
    if lane is None:
        raise vehicle_error(
            f'Vehicle {label}: stop lane "{stop.lane}" is not a passenger driving lane'
        )
    if lane.edge_id not in edges:
        raise vehicle_error(
            f'Vehicle {label}: stop lane "{stop.lane}" is not part of its route'
        )
    if not 0 <= stop.startPos < stop.endPos <= lane.length:
        raise vehicle_error(
            f"Vehicle {label}: stop positions must satisfy"
            f" 0 <= startPos < endPos <= {lane.length:.2f}"
        )
    if stop.duration < 0:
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
            f"Vehicle {label}: stop on {stop.lane} is behind departPos {departs_at}"
        )

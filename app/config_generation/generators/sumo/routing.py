"""SUMO routes for the scene's vehicles."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.config_generation.generators.sumo.anchors import (
    MIN_LANE_POSITION_MARGIN,
    RouteAnchor,
    nearest_edge,
    precise_endpoint_anchor,
)
from app.config_generation.generators.sumo.errors import vehicle_error, vehicle_label
from app.config_generation.generators.sumo.geometry import Point, route_direction
from app.config_generation.generators.sumo.network import SumoNetwork
from app.config_generation.generators.sumo.shortest_path import shortest_path
from app.config_generation.generators.sumo.vehicle_checks import (
    assert_manual_departure_matches,
    check_manual_edges,
    check_vehicle_settings,
)
from app.scenario_format.entities import Car, Position


@dataclass(frozen=True)
class SumoRoute:
    edges: str
    depart: RouteAnchor | None = None
    arrival: RouteAnchor | None = None


def build_sumo_routes(
    network: SumoNetwork, cars: Sequence[Car], shift: Point
) -> list[SumoRoute]:
    """One route per car, in the order of `cars`; `shift` moves editor
    coordinates into SUMO ones."""
    return [
        _route(network, car, vehicle_label(car, index), shift)
        for index, car in enumerate(cars)
    ]


def _route(network: SumoNetwork, car: Car, label: str, shift: Point) -> SumoRoute:
    manual_edges = (car.sumo_edges or "").split()
    points = [_to_sumo(point, shift) for point in (car, *car.points)]
    if manual_edges:
        check_manual_edges(network, label, manual_edges)
        edges = manual_edges
    elif car.points:
        edges = _edge_route(network, points, label)
    else:
        raise vehicle_error(f"Vehicle {label} has no route points")
    check_vehicle_settings(network, car, label, edges)
    depart = precise_endpoint_anchor(network, points[0], edges, "depart")
    arrival = None
    if car.points:
        arrival = precise_endpoint_anchor(network, points[-1], edges, "arrival")
    if depart is None and manual_edges:
        assert_manual_departure_matches(car, label, edges)
    if _arrives_behind(depart, arrival, edges):
        depart = arrival = None
    return SumoRoute(" ".join(edges), depart, arrival)


def _to_sumo(point: Position, shift: Point) -> Point:
    return Point(point.x + shift.x, point.y + shift.y)


def _arrives_behind(
    depart: RouteAnchor | None, arrival: RouteAnchor | None, edges: list[str]
) -> bool:
    return (
        depart is not None
        and arrival is not None
        and len(edges) == 1
        and depart.edge_id == arrival.edge_id
        and arrival.pos <= depart.pos + MIN_LANE_POSITION_MARGIN
    )


def _edge_route(network: SumoNetwork, points: list[Point], label: str) -> list[str]:
    """Snaps every point to a lane and joins them by shortest paths."""
    snapped = [
        nearest_edge(network.lanes, point, route_direction(points, index))
        for index, point in enumerate(points)
    ]
    route = snapped[:1]
    for start, destination in zip(snapped, snapped[1:]):
        segment = shortest_path(network, start, destination)
        if not segment:
            raise vehicle_error(
                f"No connected SUMO route for vehicle {label}"
                f" between edges {start} and {destination}"
            )
        route += segment[1:]
    return route

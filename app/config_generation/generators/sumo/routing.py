"""SUMO routes for the scene's vehicles (buildSumoRoutes in sumoNetwork.ts)."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.config_generation.generators.sumo.anchors import (
    MIN_LANE_POSITION_MARGIN,
    RouteAnchor,
    nearest_lane,
    precise_endpoint_anchor,
)
from app.config_generation.generators.sumo.errors import vehicle_error, vehicle_label
from app.config_generation.generators.sumo.geometry import Point, route_direction
from app.config_generation.generators.sumo.js import js_words
from app.config_generation.generators.sumo.network import SumoNetwork
from app.config_generation.generators.sumo.shortest_path import shortest_path
from app.config_generation.generators.sumo.vehicle_checks import (
    assert_manual_departure_matches,
    check_vehicle_settings,
)
from app.scenario_format.entities import Car, Position


@dataclass(frozen=True)
class SumoRoute:
    edges: str
    depart: RouteAnchor | None = None
    arrival: RouteAnchor | None = None
    warnings: tuple[str, ...] = ()


def build_sumo_routes(
    network: SumoNetwork, cars: Sequence[Car], map_offsets: Point
) -> list[SumoRoute]:
    """One route per car, in the order of `cars`."""
    return [
        _route(network, car, vehicle_label(car, index), map_offsets)
        for index, car in enumerate(cars)
    ]


def _route(network: SumoNetwork, car: Car, label: str, map_offsets: Point) -> SumoRoute:
    manual_edges = js_words(car.sumo_edges)
    spawn = _to_sumo(car, network, map_offsets)
    if not car.points:
        return _manual_route(network, car, label, manual_edges, spawn)

    points = [spawn] + [_to_sumo(p, network, map_offsets) for p in car.points]
    edges = manual_edges or _edge_route(network, points, label)
    check_vehicle_settings(network, car, label, edges)
    depart = precise_endpoint_anchor(network, points[0], edges, "depart")
    arrival = precise_endpoint_anchor(network, points[-1], edges, "arrival")
    warnings = []
    if depart is None:
        if manual_edges:
            assert_manual_departure_matches(car, label, edges, depart)
        warnings.append("precise departure lane/position is ambiguous")
    if arrival is None:
        warnings.append("precise arrival lane/position is ambiguous")
    if _arrives_behind(depart, arrival, edges):
        depart = arrival = None
        warnings.append("arrival is not ahead of departure on the single-edge route")
    return SumoRoute(" ".join(edges), depart, arrival, tuple(warnings))


def _manual_route(
    network: SumoNetwork, car: Car, label: str, edges: list[str], spawn: Point
) -> SumoRoute:
    """A vehicle without route points needs its edges set by hand."""
    if not edges:
        raise vehicle_error(f"Vehicle {label} has no route points")
    check_vehicle_settings(network, car, label, edges)
    depart = precise_endpoint_anchor(network, spawn, edges, "depart")
    assert_manual_departure_matches(car, label, edges, depart)
    return SumoRoute(" ".join(edges), depart)


def _to_sumo(point: Position, network: SumoNetwork, map_offsets: Point) -> Point:
    return Point(
        point.x + map_offsets.x + network.offset.x,
        point.y + map_offsets.y + network.offset.y,
    )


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
        nearest_lane(network.lanes, point, route_direction(points, index)).edge_id
        for index, point in enumerate(points)
    ]
    route: list[str] = []
    for start, destination in zip(snapped, snapped[1:]):
        segment = shortest_path(network, start, destination)
        if not segment:
            raise vehicle_error(
                f"No connected SUMO route for vehicle {label}"
                f" between edges {start} and {destination}"
            )
        route += segment[1:] if route and route[-1] == segment[0] else segment
    return [edge for i, edge in enumerate(route) if i == 0 or route[i - 1] != edge]

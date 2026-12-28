"""Snapping scene points to SUMO lanes."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.config_generation.generators.sumo.geometry import (
    Point,
    ShapeProjection,
    distance_to_shape,
    dot,
    polyline_length,
)
from app.config_generation.generators.sumo.network import Lane, SumoNetwork

MAX_PRECISE_SNAP_DISTANCE = 10
MAX_DIRECTIONAL_SNAP_DISTANCE_DELTA = 2
MIN_LANE_POSITION_MARGIN = 0.1

Endpoint = Literal["depart", "arrival"]


@dataclass(frozen=True)
class RouteAnchor:
    """A lane and a position along it, in SUMO lane metres."""

    edge_id: str
    lane_index: int
    pos: float


def nearest_edge(lanes: Sequence[Lane], point: Point, direction: Point | None) -> str:
    """The edge of the closest lane, preferring lanes that run along `direction`."""
    near = _projections_near(lanes, point)
    limit = min(p.distance for _, p in near) + MAX_DIRECTIONAL_SNAP_DISTANCE_DELTA
    pool = [(lane, p) for lane, p in near if p.distance <= limit]
    if direction is None:
        return min(pool, key=lambda item: item[1].distance)[0].edge_id
    pool = [(lane, p) for lane, p in pool if dot(direction, p.direction) > 0] or pool

    def score(item: tuple[Lane, ShapeProjection]) -> float:
        projection = item[1]
        return projection.distance + (1 - dot(direction, projection.direction)) * 10

    return min(pool, key=score)[0].edge_id


def _projections_near(
    lanes: Sequence[Lane], point: Point
) -> list[tuple[Lane, ShapeProjection]]:
    """Projections onto every lane that can be within the snapping window of
    the nearest one, in lane order; far lanes are skipped by their bounding
    boxes, which gives the same lanes as projecting onto all of them."""
    bounds = sorted((lane.distance_bound(point), i) for i, lane in enumerate(lanes))
    projections: dict[int, ShapeProjection] = {}
    nearest = math.inf
    for bound, index in bounds:
        if bound > nearest + MAX_DIRECTIONAL_SNAP_DISTANCE_DELTA:
            break
        projections[index] = distance_to_shape(point, lanes[index].shape)
        nearest = min(nearest, projections[index].distance)
    return [(lanes[index], projections[index]) for index in sorted(projections)]


def precise_endpoint_anchor(
    network: SumoNetwork, point: Point, edges: Sequence[str], endpoint: Endpoint
) -> RouteAnchor | None:
    """The lane of the route's first or last edge within snapping distance."""
    edge_id = edges[0] if endpoint == "depart" else edges[-1]
    best: tuple[Lane, ShapeProjection] | None = None
    for lane in network.lanes:
        if lane.edge_id != edge_id or not _connects(network, lane, edges, endpoint):
            continue
        projection = distance_to_shape(point, lane.shape)
        if projection.distance <= MAX_PRECISE_SNAP_DISTANCE and (
            best is None or projection.distance < best[1].distance
        ):
            best = (lane, projection)
    return lane_anchor(*best) if best else None


def _connects(
    network: SumoNetwork, lane: Lane, edges: Sequence[str], endpoint: Endpoint
) -> bool:
    """Whether the lane leads into (depart) or comes from (arrival) the route."""
    if len(edges) < 2:
        return True
    if endpoint == "depart":
        links = network.lane_links.get((edges[0], edges[1]), frozenset())
        return any(from_lane == lane.index for from_lane, _ in links)
    links = network.lane_links.get((edges[-2], edges[-1]), frozenset())
    return any(to_lane == lane.index for _, to_lane in links)


def lane_anchor(lane: Lane, projection: ShapeProjection) -> RouteAnchor:
    position = projection.position / polyline_length(lane.shape) * lane.length
    # netconvert writes lanes down to 0.1 m, too short for the margin.
    margin = (
        MIN_LANE_POSITION_MARGIN if lane.length > 2 * MIN_LANE_POSITION_MARGIN else 0
    )
    return RouteAnchor(
        lane.edge_id, lane.index, max(margin, min(lane.length - margin, position))
    )

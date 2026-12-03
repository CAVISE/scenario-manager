"""Snapping scene points to SUMO lanes (nearestLane, preciseEndpointAnchor)."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.config_generation.generators.sumo.errors import vehicle_error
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
    lane_id: str
    lane_index: int
    pos: float
    distance: float


def nearest_lane(
    lanes: Sequence[Lane], point: Point, direction: Point | None
) -> RouteAnchor:
    """The closest driving lane, preferring lanes that run along `direction`."""
    candidates = [lane for lane in lanes if lane.is_driving] or list(lanes)
    projected = _projections_near(candidates, point)
    nearest = min((p.distance for p in projected.values()), default=math.inf)
    limit = nearest + MAX_DIRECTIONAL_SNAP_DISTANCE_DELTA
    local = [
        (lane, projected[index])
        for index, lane in enumerate(candidates)
        if index in projected and projected[index].distance <= limit
    ]
    pool = local
    if direction is not None:
        pool = [
            (lane, p)
            for lane, p in local
            if p.direction is not None and dot(direction, p.direction) > 0
        ] or local

    best: RouteAnchor | None = None
    best_score = math.inf
    for lane, projection in pool:
        score = projection.distance
        if direction is not None and projection.direction is not None:
            score += (1 - dot(direction, projection.direction)) * 10
        if score < best_score:
            best_score = score
            best = lane_anchor(lane, projection)
    if best is None:
        raise vehicle_error("Could not match route point to a directed SUMO lane")
    return best


def _projections_near(
    lanes: Sequence[Lane], point: Point
) -> dict[int, ShapeProjection]:
    """Projections onto every lane that can be within the snapping window of
    the nearest one; far lanes are skipped by their bounding boxes, which
    gives the same lanes as projecting onto all of them."""
    bounds = sorted(
        (lane.distance_bound(point), index) for index, lane in enumerate(lanes)
    )
    projections: dict[int, ShapeProjection] = {}
    nearest = math.inf
    for bound, index in bounds:
        # The slack covers rounding differences between the bound and the
        # exact distance.
        if (
            bound - 1e-9 * max(1.0, bound)
            > nearest + MAX_DIRECTIONAL_SNAP_DISTANCE_DELTA
        ):
            break
        projection = distance_to_shape(point, lanes[index].shape)
        projections[index] = projection
        nearest = min(nearest, projection.distance)
    return projections


def precise_endpoint_anchor(
    network: SumoNetwork, point: Point, edges: Sequence[str], endpoint: Endpoint
) -> RouteAnchor | None:
    """The lane of the route's first or last edge within snapping distance.

    The editor passes no direction here, so only the distance counts.
    """
    if not edges:
        return None
    edge_id = edges[0] if endpoint == "depart" else edges[-1]
    best: RouteAnchor | None = None
    best_distance = math.inf
    for lane in network.lanes:
        if lane.edge_id != edge_id or not lane.is_driving:
            continue
        if not _connects(network, lane, edges, endpoint):
            continue
        projection = distance_to_shape(point, lane.shape)
        distance = projection.distance
        if distance > MAX_PRECISE_SNAP_DISTANCE:
            continue
        if distance < best_distance:
            best_distance = distance
            best = lane_anchor(lane, projection)
    return best


def _connects(
    network: SumoNetwork, lane: Lane, edges: Sequence[str], endpoint: Endpoint
) -> bool:
    """Whether the lane leads into (depart) or comes from (arrival) the route."""
    if len(edges) < 2:
        return True
    if endpoint == "depart":
        return any(
            c.from_edge == edges[0]
            and c.from_lane == lane.index
            and c.to_edge == edges[1]
            for c in network.connections
        )
    return any(
        c.from_edge == edges[-2] and c.to_edge == edges[-1] and c.to_lane == lane.index
        for c in network.connections
    )


def lane_anchor(lane: Lane, projection: ShapeProjection) -> RouteAnchor:
    geometric_length = polyline_length(lane.shape)
    position = projection.position
    if geometric_length > 0:
        position = position / geometric_length * lane.length
    return RouteAnchor(
        lane.edge_id,
        lane.id,
        lane.index,
        _clamp_lane_position(position, lane.length),
        projection.distance,
    )


def _clamp_lane_position(position: float, lane_length: float) -> float:
    if lane_length <= MIN_LANE_POSITION_MARGIN * 2:
        return max(0.0, min(lane_length, position))
    return max(
        MIN_LANE_POSITION_MARGIN,
        min(lane_length - MIN_LANE_POSITION_MARGIN, position),
    )

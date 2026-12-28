"""Plane geometry of SUMO lane shapes."""

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True)
class ShapeProjection:
    """The point of a shape nearest to a query point."""

    distance: float
    direction: Point  # unit vector of the nearest segment
    position: float  # along the shape


def dot(a: Point, b: Point) -> float:
    return a.x * b.x + a.y * b.y


def polyline_length(shape: Sequence[Point]) -> float:
    return sum(math.hypot(b.x - a.x, b.y - a.y) for a, b in zip(shape, shape[1:]))


def distance_to_shape(point: Point, shape: Sequence[Point]) -> ShapeProjection:
    best = ShapeProjection(math.inf, Point(0.0, 0.0), 0.0)
    length_before_segment = 0.0
    for start, end in zip(shape, shape[1:]):
        dx = end.x - start.x
        dy = end.y - start.y
        length = math.hypot(dx, dy)
        if length <= 1e-6:
            continue
        along = ((point.x - start.x) * dx + (point.y - start.y) * dy) / length**2
        projection = max(0.0, min(1.0, along))
        distance = math.hypot(
            point.x - (start.x + projection * dx), point.y - (start.y + projection * dy)
        )
        if distance < best.distance:
            best = ShapeProjection(
                distance,
                Point(dx / length, dy / length),
                length_before_segment + projection * length,
            )
        length_before_segment += length
    return best


def route_direction(points: Sequence[Point], index: int) -> Point | None:
    """Unit direction of travel at points[index]; None when undefined."""
    if index + 1 < len(points):
        start, end = points[index], points[index + 1]
    elif index > 0:
        start, end = points[index - 1], points[index]
    else:
        return None
    dx = end.x - start.x
    dy = end.y - start.y
    length = math.hypot(dx, dy)
    return None if length < 1e-6 else Point(dx / length, dy / length)

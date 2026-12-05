"""Plane geometry of SUMO lane shapes (sumoNetwork.ts helpers)."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from app.config_generation.generators.sumo.js import js_hypot


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True)
class ShapeProjection:
    """The point of a shape nearest to a query point."""

    distance_squared: float
    direction: Point | None
    position: float

    @property
    def distance(self) -> float:
        return math.sqrt(self.distance_squared)


def dot(a: Point, b: Point) -> float:
    return a.x * b.x + a.y * b.y


def polyline_length(shape: Sequence[Point]) -> float:
    result = 0.0  # a plain loop: sum() compensates on Python 3.12+
    for start, end in zip(shape, shape[1:]):
        result += js_hypot(end.x - start.x, end.y - start.y)
    return result


def distance_to_shape(point: Point, shape: Sequence[Point]) -> ShapeProjection:
    best = ShapeProjection(math.inf, None, 0.0)
    length_before_segment = 0.0
    for start, end in zip(shape, shape[1:]):
        dx = end.x - start.x
        dy = end.y - start.y
        length_squared = dx * dx + dy * dy
        if length_squared <= 1e-12:
            continue
        along = ((point.x - start.x) * dx + (point.y - start.y) * dy) / length_squared
        projection = max(0.0, min(1.0, along))
        off_x = point.x - (start.x + projection * dx)
        off_y = point.y - (start.y + projection * dy)
        distance_squared = off_x * off_x + off_y * off_y
        if distance_squared < best.distance_squared:
            length = math.sqrt(length_squared)
            best = ShapeProjection(
                distance_squared,
                Point(dx / length, dy / length),
                length_before_segment + projection * length,
            )
        length_before_segment += math.sqrt(length_squared)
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
    length = js_hypot(dx, dy)
    return None if length < 1e-6 else Point(dx / length, dy / length)

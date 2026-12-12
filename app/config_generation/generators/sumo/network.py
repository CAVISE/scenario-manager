"""The passenger road graph of a SUMO network written by netconvert."""

import math
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

from app.config_generation.generators.sumo.errors import network_error
from app.config_generation.generators.sumo.geometry import Point, polyline_length

NON_DRIVING_LANE_TYPES = frozenset(
    {"biking", "border", "bus_stop", "parking", "shoulder", "sidewalk", "walking"}
)


@dataclass(frozen=True, slots=True)
class Lane:
    id: str
    edge_id: str
    index: int
    length: float
    type: str
    shape: tuple[Point, ...]
    bounds: tuple[float, float, float, float]
    """min x, min y, max x, max y of the shape, to skip far lanes quickly."""

    @property
    def is_driving(self) -> bool:
        return self.type not in NON_DRIVING_LANE_TYPES

    def distance_bound(self, point: Point) -> float:
        """A lower bound of the distance from `point` to the shape."""
        min_x, min_y, max_x, max_y = self.bounds
        dx = max(min_x - point.x, 0.0, point.x - max_x)
        dy = max(min_y - point.y, 0.0, point.y - max_y)
        return math.sqrt(dx * dx + dy * dy)


@dataclass(frozen=True)
class LaneConnection:
    from_edge: str
    from_lane: int
    to_edge: str
    to_lane: int


@dataclass(frozen=True)
class SumoNetwork:
    offset: Point  # location@netOffset
    lanes: tuple[Lane, ...]
    connections: tuple[LaneConnection, ...]
    edge_lengths: Mapping[str, float]  # longest passenger lane, in document order
    successors: Mapping[str, tuple[str, ...]]


# A parsed 50 MB network takes a few hundred MB; keep only the last two.
@lru_cache(maxsize=2)
def parse_network(text: str) -> SumoNetwork:
    return _parse(text)


def _parse(text: str) -> SumoNetwork:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise network_error("SUMO network contains invalid XML") from None
    location = root.find("location")
    offset = _point(location.get("netOffset", "0,0") if location is not None else "0,0")
    lanes: list[Lane] = []
    edge_lengths: dict[str, float] = {}
    for edge in root.iter("edge"):
        edge_id = edge.get("id", "")
        if not edge_id or edge.get("function") == "internal":
            continue
        parsed = (_lane(edge_id, lane) for lane in edge.findall("lane"))
        kept = [lane for lane in parsed if lane is not None]
        lanes += kept
        if kept:
            edge_lengths[edge_id] = max(lane.length for lane in kept)
    if not lanes:
        raise network_error("SUMO network contains no passenger vehicle edges")
    successors, connections = _connections(root, edge_lengths)
    return SumoNetwork(offset, tuple(lanes), connections, edge_lengths, successors)


def _point(text: str) -> Point:
    x, y = text.split(",")[:2]
    return Point(float(x), float(y))


def _lane(edge_id: str, lane: ET.Element) -> Lane | None:
    if not _allows_passenger(lane):
        return None
    shape = tuple(_point(item) for item in lane.get("shape", "").split())
    if len(shape) < 2:
        return None
    length = float(lane.get("length", 0)) or polyline_length(shape)
    xs = [point.x for point in shape]
    ys = [point.y for point in shape]
    bounds = (min(xs), min(ys), max(xs), max(ys))
    return Lane(
        id=lane.get("id", ""),
        edge_id=edge_id,
        index=int(lane.get("index", 0)),
        length=length,
        type=lane.get("type", "").lower(),
        shape=shape,
        bounds=bounds,
    )


def _allows_passenger(lane: ET.Element) -> bool:
    allowed = lane.get("allow", "").split()
    if allowed and "passenger" not in allowed:
        return False
    disallowed = lane.get("disallow", "").split()
    return "all" not in disallowed and "passenger" not in disallowed


def _connections(
    root: ET.Element, edge_lengths: Mapping[str, float]
) -> tuple[dict[str, tuple[str, ...]], tuple[LaneConnection, ...]]:
    successors: dict[str, dict[str, None]] = {edge: {} for edge in edge_lengths}
    lane_connections = []
    for connection in root.iter("connection"):
        source = connection.get("from", "")
        destination = connection.get("to", "")
        if source not in successors or destination not in edge_lengths:
            continue
        successors[source][destination] = None  # an insertion-ordered set
        from_lane = connection.get("fromLane")
        to_lane = connection.get("toLane")
        if from_lane is not None and to_lane is not None:
            lane_connections.append(
                LaneConnection(source, int(from_lane), destination, int(to_lane))
            )
    ordered = {edge: tuple(targets) for edge, targets in successors.items()}
    return ordered, tuple(lane_connections)


def coordinate_offsets(network: SumoNetwork, map_offsets: Point) -> Point:
    """Editor-to-SUMO shift for polygons."""
    return Point(
        map_offsets.x + network.offset.x,
        map_offsets.y + network.offset.y,
    )

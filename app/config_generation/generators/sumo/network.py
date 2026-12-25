"""The passenger road graph of a SUMO network written by netconvert."""

import math
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

from app.config_generation.generators.sumo.errors import network_error
from app.config_generation.generators.sumo.geometry import Point

# Lane types from the OpenDRIVE map that cars cannot drive on.
NON_DRIVING_LANE_TYPES = frozenset(
    {
        "bicycle",
        "biking",
        "border",
        "bus_stop",
        "parking",
        "shoulder",
        "sidewalk",
        "walking",
    }
)


@dataclass(frozen=True, slots=True)
class Lane:
    id: str
    edge_id: str
    index: int
    length: float
    shape: tuple[Point, ...]
    bounds: tuple[float, float, float, float]
    """min x, min y, max x, max y of the shape, to skip far lanes quickly."""

    def distance_bound(self, point: Point) -> float:
        """A lower bound of the distance from `point` to the shape."""
        min_x, min_y, max_x, max_y = self.bounds
        dx = max(min_x - point.x, 0.0, point.x - max_x)
        dy = max(min_y - point.y, 0.0, point.y - max_y)
        return math.sqrt(dx * dx + dy * dy)


@dataclass(frozen=True)
class SumoNetwork:
    offset: Point  # location@netOffset
    lanes: tuple[Lane, ...]  # the lanes passenger cars can drive on
    edge_lengths: Mapping[str, float]  # edges of those lanes, in document order
    successors: Mapping[str, tuple[str, ...]]
    lane_links: Mapping[tuple[str, str], frozenset[tuple[int, int]]]
    """(from edge, to edge) -> {(from lane index, to lane index)}"""


# A parsed 50 MB network takes a few hundred MB; keep only the last two.
@lru_cache(maxsize=2)
def parse_network(text: str) -> SumoNetwork:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise network_error("SUMO network contains invalid XML") from None
    lanes = tuple(
        _lane(edge.attrib["id"], lane)
        for edge in root.iter("edge")
        if edge.get("function") != "internal"
        for lane in edge.findall("lane")
        if _drivable(lane)
    )
    if not lanes:
        raise network_error("SUMO network contains no passenger vehicle edges")
    edge_lengths: dict[str, float] = {}
    for lane in lanes:
        edge_lengths[lane.edge_id] = max(lane.length, edge_lengths.get(lane.edge_id, 0))
    drivable = {(lane.edge_id, lane.index) for lane in lanes}
    successors: dict[str, dict[str, None]] = {edge: {} for edge in edge_lengths}
    lane_links: dict[tuple[str, str], set[tuple[int, int]]] = defaultdict(set)
    for connection in root.iter("connection"):
        source, destination = connection.get("from", ""), connection.get("to", "")
        from_lane = int(connection.get("fromLane", -1))
        to_lane = int(connection.get("toLane", -1))
        # Shoulders are linked too; only links between drivable lanes count.
        if (source, from_lane) in drivable and (destination, to_lane) in drivable:
            successors[source][destination] = None  # an insertion-ordered set
            lane_links[source, destination].add((from_lane, to_lane))
    location = next(root.iter("location"))
    return SumoNetwork(
        offset=_point(location.attrib["netOffset"]),
        lanes=lanes,
        edge_lengths=edge_lengths,
        successors={edge: tuple(targets) for edge, targets in successors.items()},
        lane_links={link: frozenset(pairs) for link, pairs in lane_links.items()},
    )


def _point(text: str) -> Point:
    x, y = text.split(",")[:2]
    return Point(float(x), float(y))


def _drivable(lane: ET.Element) -> bool:
    allowed = lane.get("allow", "").split()
    disallowed = lane.get("disallow", "").split()
    return (
        lane.get("type", "").lower() not in NON_DRIVING_LANE_TYPES
        and (not allowed or "passenger" in allowed)
        and "all" not in disallowed
        and "passenger" not in disallowed
    )


def _lane(edge_id: str, lane: ET.Element) -> Lane:
    shape = tuple(_point(item) for item in lane.attrib["shape"].split())
    xs = [point.x for point in shape]
    ys = [point.y for point in shape]
    return Lane(
        id=lane.attrib["id"],
        edge_id=edge_id,
        index=int(lane.attrib["index"]),
        length=float(lane.attrib["length"]),
        shape=shape,
        bounds=(min(xs), min(ys), max(xs), max(ys)),
    )

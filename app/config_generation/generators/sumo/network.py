"""The passenger road graph of a SUMO network (parseNetwork in sumoNetwork.ts)."""

import hashlib
import math
import re
from collections.abc import Mapping
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

from app.config_generation.generators.sumo.errors import network_error
from app.config_generation.generators.sumo.geometry import Point, polyline_length
from app.config_generation.generators.sumo.js import (
    WHITESPACE,
    js_split_whitespace,
    js_to_number,
    js_trim,
)
from app.config_generation.generators.sumo.net_xml import (
    Attributes,
    NetXml,
    read_net_xml,
)
from app.config_generation.generator import GenerationError

NON_DRIVING_LANE_TYPES = frozenset(
    {"biking", "border", "bus_stop", "parking", "shoulder", "sidewalk", "walking"}
)
_NET_ROOT = re.compile(f"<{WHITESPACE}*net(?:{WHITESPACE}|>)", re.I | re.ASCII)
# A parsed 50 MB network takes a few hundred MB; keep only the last two.
_CACHE_SIZE = 2
_cache: "OrderedDict[str, SumoNetwork | GenerationError]" = OrderedDict()
_cache_lock = Lock()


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


def is_sumo_net_xml(text: str) -> bool:
    """Whether an uploaded file looks like a SUMO network (isSumoNetXml)."""
    if not _NET_ROOT.search(text):
        return False
    try:
        read_net_xml(text)
    except GenerationError:
        return False
    return True


def parse_network(text: str) -> SumoNetwork:
    """The parsed network, cached by content hash; a network that fails to
    parse fails again from the cache, without parsing it a second time."""
    key = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
    with _cache_lock:
        cached = _cache.get(key)
        if cached is not None:
            _cache.move_to_end(key)
    if cached is None:
        try:
            cached = _parse(text)
        except GenerationError as exc:
            cached = exc
        with _cache_lock:
            _cache[key] = cached
            while len(_cache) > _CACHE_SIZE:
                _cache.popitem(last=False)
    if isinstance(cached, GenerationError):
        raise GenerationError(str(cached), code=cached.code)
    return cached


def _parse(text: str) -> SumoNetwork:
    xml = read_net_xml(text)
    offset = _net_offset(xml)
    lanes: list[Lane] = []
    edge_lengths: dict[str, float] = {}
    for edge in xml.edges:
        edge_id = edge.attributes.get("id")
        if not edge_id or edge.attributes.get("function") == "internal":
            continue
        kept = [lane for lane in (_lane(edge_id, a) for a in edge.lanes) if lane]
        lanes += kept
        if kept:
            edge_lengths[edge_id] = max(lane.length for lane in kept)
    if not lanes:
        raise network_error("SUMO network contains no passenger vehicle edges")
    successors, connections = _connections(xml, edge_lengths)
    return SumoNetwork(offset, tuple(lanes), connections, edge_lengths, successors)


def _net_offset(xml: NetXml) -> Point:
    value = (xml.location or {}).get("netOffset", "0,0")
    numbers = [js_to_number(item) for item in value.split(",")]
    if len(numbers) != 2 or not all(math.isfinite(n) for n in numbers):
        raise network_error(f"Invalid SUMO coordinate pair: {value}")
    return Point(numbers[0], numbers[1])


def _lane(edge_id: str, attributes: Attributes) -> Lane | None:
    if not _allows_passenger(attributes):
        return None
    shape = _shape(attributes.get("shape", ""))
    if len(shape) < 2:
        return None
    length = js_to_number(attributes.get("length", ""))
    if not (math.isfinite(length) and length > 0):
        length = polyline_length(shape)
    index = _integer(attributes.get("index"))
    lane_id = attributes.get("id")
    if not lane_id or index is None or length <= 0:
        return None
    lane_type = js_trim(attributes.get("type", "")).lower()
    xs = [point.x for point in shape]
    ys = [point.y for point in shape]
    bounds = (min(xs), min(ys), max(xs), max(ys))
    return Lane(lane_id, edge_id, index, length, lane_type, shape, bounds)


def _allows_passenger(attributes: Attributes) -> bool:
    allowed = js_trim(attributes.get("allow", ""))
    if allowed and "passenger" not in js_split_whitespace(allowed):
        return False
    disallowed = js_split_whitespace(attributes.get("disallow", ""))
    return "all" not in disallowed and "passenger" not in disallowed


def _shape(value: str) -> tuple[Point, ...]:
    points = []
    for item in js_split_whitespace(value):
        numbers = [js_to_number(part) for part in item.split(",")[:2]]
        if len(numbers) == 2 and all(math.isfinite(n) for n in numbers):
            points.append(Point(numbers[0], numbers[1]))
    return tuple(points)


def _integer(value: str | None) -> int | None:
    """An attribute that Number() turns into an integer; None otherwise."""
    if value is None:
        return None
    number = js_to_number(value)
    return int(number) if number.is_integer() else None


def _connections(
    xml: NetXml, edge_lengths: Mapping[str, float]
) -> tuple[dict[str, tuple[str, ...]], tuple[LaneConnection, ...]]:
    successors: dict[str, dict[str, None]] = {edge: {} for edge in edge_lengths}
    lane_connections = []
    for attributes in xml.connections:
        source = attributes.get("from")
        destination = attributes.get("to")
        if not source or not destination:
            continue
        if source not in successors or destination not in edge_lengths:
            continue
        successors[source][destination] = None  # an insertion-ordered set
        from_lane = _integer(attributes.get("fromLane"))
        to_lane = _integer(attributes.get("toLane"))
        if from_lane is not None and to_lane is not None:
            lane_connections.append(
                LaneConnection(source, from_lane, destination, to_lane)
            )
    ordered = {edge: tuple(targets) for edge, targets in successors.items()}
    return ordered, tuple(lane_connections)


def coordinate_offsets(network: SumoNetwork, map_offsets: Point) -> Point:
    """Editor-to-SUMO shift for polygons (getSumoCoordinateOffsets)."""
    return Point(
        map_offsets.x + network.offset.x,
        map_offsets.y + network.offset.y,
    )

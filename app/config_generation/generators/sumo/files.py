"""The text of the SUMO files (sumo.ts).

Values the editor inserted into attributes unescaped are escaped here; that
changes nothing for ordinary ids and names.
"""

import math
import re
from collections.abc import Mapping, Sequence

from app.config_generation.generators.sumo.errors import vehicle_error, vehicle_label
from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.js import js_trim
from app.config_generation.generators.sumo.routing import SumoRoute
from app.config_generation.text import js_fixed, js_number
from app.scenario_format.entities import Building, Car, SumoStop
from app.scenario_format.settings import SimulationSettings
from app.scenario_format.settings.simulators import SumoVehicleType

XML_HEADER = "<?xml version='1.0' encoding='UTF-8'?>"
ADDITIONAL_ROOT = (
    '<additional xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
    ' xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/additional_file.xsd">'
)
DEFAULT_DEPART = 0.05
DEFAULT_MAX_SPEED = 16.665
_LINE_START = re.compile(r"^[^\n\r\u2028\u2029]*[/\\]")  # JS /^.*[/\\]/
_NET_SUFFIX = re.compile(r"\.net\.xml\Z", re.IGNORECASE | re.ASCII)
_XODR_SUFFIX = re.compile(r"\.xodr\Z", re.IGNORECASE | re.ASCII)
_UNSAFE_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def xml_attribute(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def sumo_net_filename(map_name: str) -> str:
    """getSumoNetFilename: the map's base name with .net.xml."""
    name = _LINE_START.sub("", js_trim(map_name), count=1)
    name = _XODR_SUFFIX.sub("", _NET_SUFFIX.sub("", name))
    return f"{name or 'Town03'}.net.xml"


def artifact_base_name(scenario_name: str) -> str:
    """The base name of the cfg/rou/poly files.

    The editor took it from the download dialog; the backend sanitizes the
    scenario name instead, so it is always a safe file name.
    """
    name = _UNSAFE_NAME.sub("_", scenario_name.strip())
    return name if re.search(r"[A-Za-z0-9]", name) else "scenario"


def render_sumocfg(settings: SimulationSettings, net_file: str, base: str) -> str:
    lines = [
        XML_HEADER,
        "<configuration>",
        "  <input>",
        f'    <net-file value="./{xml_attribute(net_file)}"/>',
        f'    <route-files value="./{xml_attribute(base)}.rou.xml"/>',
        f'    <additional-files value="./{xml_attribute(base)}.poly.xml"/>',
        "  </input>",
    ]
    if settings.sumo.full_output:
        lines += [
            "  <output>",
            '    <full-output value="sumo_full_output.xml"/>',
            "  </output>",
        ]
    lines += [
        "  <time>",
        f'    <step-length value="{js_number(settings.artery.sumo_step_length)}"/>',
        "  </time>",
        '  <num-clients value="1"/>',
        "</configuration>",
    ]
    return "\n".join(lines)


def render_routes(
    settings: SimulationSettings,
    cars: Sequence[Car],
    routes: Mapping[int, SumoRoute],
) -> str:
    """`routes` holds the generated route of each car, by its index."""
    vtypes = "".join(_vtype(vtype) + "\n" for vtype in settings.sumo.vtypes)
    order = sorted(range(len(cars)), key=lambda i: (_depart(cars[i]), i))
    vehicles = "\n".join(_vehicle(cars[i], i, routes.get(i)) for i in order)
    return f"{XML_HEADER}\n<routes>\n{vtypes}{vehicles}\n</routes>"


def render_polygons(buildings: Sequence[Building], offsets: Point) -> str:
    polygons = "\n".join(
        _polygon(building, index, offsets) for index, building in enumerate(buildings)
    )
    return f"{XML_HEADER}\n{ADDITIONAL_ROOT}\n{polygons}\n</additional>"


def _vtype(vtype: SumoVehicleType) -> str:
    return (
        f'  <vType id="{xml_attribute(vtype.id)}"'
        f' minGap="{js_number(vtype.minGap)}"'
        f' tau="{js_number(vtype.tau)}"'
        f' vClass="{xml_attribute(vtype.vClass)}"'
        f' carFollowModel="{xml_attribute(vtype.carFollowModel)}"'
        f' speedFactor="{xml_attribute(vtype.speedFactor)}"/>'
    )


def _depart(car: Car) -> float:
    return DEFAULT_DEPART if car.sumo_depart is None else car.sumo_depart


def _vehicle(car: Car, index: int, route: SumoRoute | None) -> str:
    edges = js_trim(car.sumo_edges or "") or (js_trim(route.edges) if route else "")
    if not edges:
        raise vehicle_error(f"Vehicle {vehicle_label(car, index)} has no SUMO route")
    anchors = route if route and js_trim(route.edges) == edges else None
    stop = _stop(car.sumo_stop, car.opencda_name or f"sumo{index}")
    attributes = " ".join(_vehicle_attributes(car, index, anchors))
    return (
        f"  <vehicle {attributes}>\n"
        f'    <route edges="{xml_attribute(edges)}"/>{stop}\n'
        "  </vehicle>"
    )


def _vehicle_attributes(car: Car, index: int, anchors: SumoRoute | None) -> list[str]:
    depart = anchors.depart if anchors else None
    arrival = anchors.arrival if anchors else None
    max_speed = DEFAULT_MAX_SPEED if car.sumo_max_speed is None else car.sumo_max_speed
    attributes = [f'id="sumo{index}"']
    if car.sumo_vtype:
        attributes.append(f'type="{xml_attribute(car.sumo_vtype)}"')
    attributes += [
        f'maxSpeed="{js_number(max_speed)}"',
        f'depart="{js_number(_depart(car))}"',
    ]
    if car.sumo_depart_lane:
        attributes.append(f'departLane="{xml_attribute(car.sumo_depart_lane)}"')
    elif depart:
        attributes.append(f'departLane="{js_number(depart.lane_index)}"')
    if car.sumo_depart_pos is not None:
        attributes.append(f'departPos="{js_number(car.sumo_depart_pos)}"')
    elif depart:
        attributes.append(f'departPos="{js_fixed(depart.pos, 2)}"')
    if arrival:
        attributes.append(f'arrivalLane="{js_number(arrival.lane_index)}"')
        attributes.append(f'arrivalPos="{js_fixed(arrival.pos, 2)}"')
    attributes.append('departSpeed="0.00"')
    return attributes


def _stop(stop: SumoStop | None, label: str) -> str:
    if stop is None:
        return ""
    lane = js_trim(stop.lane)
    if not lane:
        raise vehicle_error(
            f"Vehicle {label}: Static stop is enabled but its Lane field is empty"
        )
    finite = math.isfinite(stop.startPos) and math.isfinite(stop.endPos)
    if not finite or stop.startPos < 0 or stop.endPos <= stop.startPos:
        raise vehicle_error(
            f"Vehicle {label}: stop positions must satisfy 0 <= startPos < endPos"
        )
    if not math.isfinite(stop.duration) or stop.duration < 0:
        raise vehicle_error(
            f"Vehicle {label}: stop duration must be a non-negative number"
        )
    return (
        f'\n    <stop lane="{xml_attribute(lane)}"'
        f' startPos="{js_number(stop.startPos)}" endPos="{js_number(stop.endPos)}"'
        f' duration="{js_number(stop.duration)}"/>'
    )


def _polygon(building: Building, index: int, offsets: Point) -> str:
    half_width = building.width / 2
    half_depth = building.depth / 2
    x = building.x + offsets.x
    y = building.y + offsets.y
    corners = [
        (x - half_width, y - half_depth),
        (x + half_width, y - half_depth),
        (x + half_width, y + half_depth),
        (x - half_width, y + half_depth),
        (x - half_width, y - half_depth),
    ]
    shape = " ".join(f"{js_fixed(cx, 6)},{js_fixed(cy, 6)}" for cx, cy in corners)
    name = xml_attribute(building.name or f"building_{index}")
    return (
        f'  <poly id="{name}" type="building" color="172,187,173" fill="1"'
        f' layer="0.00" shape="{shape}"/>'
    )

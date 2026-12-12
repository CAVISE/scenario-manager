"""The text of the SUMO files."""

import re
from collections.abc import Sequence

from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.routing import SumoRoute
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
_UNSAFE_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def xml_attribute(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def artifact_base_name(scenario_name: str) -> str:
    """The base name of the cfg/rou/poly files: the scenario name made safe."""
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
        f'    <step-length value="{settings.artery.sumo_step_length}"/>',
        "  </time>",
        '  <num-clients value="1"/>',
        "</configuration>",
    ]
    return "\n".join(lines)


def render_routes(
    settings: SimulationSettings, cars: Sequence[Car], routes: Sequence[SumoRoute]
) -> str:
    """`routes[i]` is the checked route of `cars[i]`."""
    vtypes = "".join(_vtype(vtype) + "\n" for vtype in settings.sumo.vtypes)
    order = sorted(range(len(cars)), key=lambda i: (_depart(cars[i]), i))
    vehicles = "\n".join(_vehicle(cars[i], i, routes[i]) for i in order)
    return f"{XML_HEADER}\n<routes>\n{vtypes}{vehicles}\n</routes>"


def render_polygons(buildings: Sequence[Building], offsets: Point) -> str:
    polygons = "\n".join(
        _polygon(building, index, offsets) for index, building in enumerate(buildings)
    )
    return f"{XML_HEADER}\n{ADDITIONAL_ROOT}\n{polygons}\n</additional>"


def _vtype(vtype: SumoVehicleType) -> str:
    return (
        f'  <vType id="{xml_attribute(vtype.id)}"'
        f' minGap="{vtype.minGap}"'
        f' tau="{vtype.tau}"'
        f' vClass="{xml_attribute(vtype.vClass)}"'
        f' carFollowModel="{xml_attribute(vtype.carFollowModel)}"'
        f' speedFactor="{xml_attribute(vtype.speedFactor)}"/>'
    )


def _depart(car: Car) -> float:
    return DEFAULT_DEPART if car.sumo_depart is None else car.sumo_depart


def _vehicle(car: Car, index: int, route: SumoRoute) -> str:
    edges = (car.sumo_edges or "").strip() or route.edges.strip()
    # Manual edges spaced unlike the generated route keep no generated anchors.
    anchors = route if route.edges.strip() == edges else None
    stop = _stop(car.sumo_stop)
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
        f'maxSpeed="{max_speed}"',
        f'depart="{_depart(car)}"',
    ]
    if car.sumo_depart_lane:
        attributes.append(f'departLane="{xml_attribute(car.sumo_depart_lane)}"')
    elif depart:
        attributes.append(f'departLane="{depart.lane_index}"')
    if car.sumo_depart_pos is not None:
        attributes.append(f'departPos="{car.sumo_depart_pos}"')
    elif depart:
        attributes.append(f'departPos="{depart.pos:.2f}"')
    if arrival:
        attributes.append(f'arrivalLane="{arrival.lane_index}"')
        attributes.append(f'arrivalPos="{arrival.pos:.2f}"')
    attributes.append('departSpeed="0.00"')
    return attributes


def _stop(stop: SumoStop | None) -> str:
    """Rendered as checked by check_vehicle_settings."""
    if stop is None:
        return ""
    return (
        f'\n    <stop lane="{xml_attribute(stop.lane.strip())}"'
        f' startPos="{stop.startPos}" endPos="{stop.endPos}"'
        f' duration="{stop.duration}"/>'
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
    shape = " ".join(f"{cx:.6f},{cy:.6f}" for cx, cy in corners)
    name = xml_attribute(building.name or f"building_{index}")
    return (
        f'  <poly id="{name}" type="building" color="172,187,173" fill="1"'
        f' layer="0.00" shape="{shape}"/>'
    )

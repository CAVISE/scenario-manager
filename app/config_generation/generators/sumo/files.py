"""The text of the SUMO files."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence

from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.routing import SumoRoute
from app.scenario_format.entities import Building, Car
from app.scenario_format.settings import SimulationSettings

ADDITIONAL_SCHEMA = {
    "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
    "xsi:noNamespaceSchemaLocation": "http://sumo.dlr.de/xsd/additional_file.xsd",
}
DEFAULT_DEPART = 0.05
DEFAULT_MAX_SPEED = 16.665
_UNSAFE_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def artifact_base_name(scenario_name: str) -> str:
    """The base name of the cfg/rou/poly files: the scenario name made safe."""
    name = _UNSAFE_NAME.sub("_", scenario_name.strip())
    return name if re.search(r"[A-Za-z0-9]", name) else "scenario"


def render_sumocfg(settings: SimulationSettings, net_file: str, base: str) -> str:
    root = ET.Element("configuration")
    inputs = ET.SubElement(root, "input")
    ET.SubElement(inputs, "net-file", value=f"./{net_file}")
    ET.SubElement(inputs, "route-files", value=f"./{base}.rou.xml")
    ET.SubElement(inputs, "additional-files", value=f"./{base}.poly.xml")
    if settings.sumo.full_output:
        output = ET.SubElement(root, "output")
        ET.SubElement(output, "full-output", value="sumo_full_output.xml")
    time = ET.SubElement(root, "time")
    ET.SubElement(time, "step-length", value=str(settings.artery.sumo_step_length))
    ET.SubElement(root, "num-clients", value="1")
    return _text(root)


def render_routes(
    settings: SimulationSettings, cars: Sequence[Car], routes: Sequence[SumoRoute]
) -> str:
    """`routes[i]` is the checked route of `cars[i]`."""
    root = ET.Element("routes")
    for vtype in settings.sumo.vtypes:
        ET.SubElement(
            root,
            "vType",
            id=vtype.id,
            minGap=str(vtype.minGap),
            tau=str(vtype.tau),
            vClass=vtype.vClass,
            carFollowModel=vtype.carFollowModel,
            speedFactor=vtype.speedFactor,
        )
    for index in sorted(range(len(cars)), key=lambda i: (_depart(cars[i]), i)):
        _vehicle(root, cars[index], index, routes[index])
    return _text(root)


def render_polygons(buildings: Sequence[Building], shift: Point) -> str:
    root = ET.Element("additional", ADDITIONAL_SCHEMA)
    for index, building in enumerate(buildings):
        ET.SubElement(
            root,
            "poly",
            id=building.name or f"building_{index}",
            type="building",
            color="172,187,173",
            fill="1",
            layer="0.00",
            shape=_rectangle(building, shift),
        )
    return _text(root)


def _depart(car: Car) -> float:
    return DEFAULT_DEPART if car.sumo_depart is None else car.sumo_depart


def _vehicle(root: ET.Element, car: Car, index: int, route: SumoRoute) -> None:
    max_speed = DEFAULT_MAX_SPEED if car.sumo_max_speed is None else car.sumo_max_speed
    attributes = {"id": f"sumo{index}"}
    if car.sumo_vtype:
        attributes["type"] = car.sumo_vtype
    attributes["maxSpeed"] = str(max_speed)
    attributes["depart"] = str(_depart(car))
    depart, arrival = route.depart, route.arrival
    if car.sumo_depart_lane:
        attributes["departLane"] = car.sumo_depart_lane
    elif depart:
        attributes["departLane"] = str(depart.lane_index)
    if car.sumo_depart_pos is not None:
        attributes["departPos"] = str(car.sumo_depart_pos)
    elif depart:
        attributes["departPos"] = f"{depart.pos:.2f}"
    if arrival:
        attributes["arrivalLane"] = str(arrival.lane_index)
        attributes["arrivalPos"] = f"{arrival.pos:.2f}"
    attributes["departSpeed"] = "0.00"
    vehicle = ET.SubElement(root, "vehicle", attributes)
    ET.SubElement(vehicle, "route", edges=route.edges)
    stop = car.sumo_stop
    if stop is not None:
        ET.SubElement(
            vehicle,
            "stop",
            lane=stop.lane,
            startPos=str(stop.startPos),
            endPos=str(stop.endPos),
            duration=str(stop.duration),
        )


def _rectangle(building: Building, shift: Point) -> str:
    x, y = building.x + shift.x, building.y + shift.y
    left, right = x - building.width / 2, x + building.width / 2
    bottom, top = y - building.depth / 2, y + building.depth / 2
    corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
    return " ".join(f"{cx:.6f},{cy:.6f}" for cx, cy in [*corners, corners[0]])


def _text(root: ET.Element) -> str:
    ET.indent(root, "  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)

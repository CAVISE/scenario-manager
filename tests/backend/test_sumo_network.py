"""SUMO network parsing and routing against the editor's sumoNetwork.ts.

Mirrors sumoNetwork.test.ts; the Town01 expectations were produced by the
editor's code (fixtures/config_generation/sumo/golden_sumo.ts.txt).
"""

import json
import math
import re
from pathlib import Path

import pytest

from app.config_generation.generator import GenerationError
from app.config_generation.generators.sumo.anchors import RouteAnchor
from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.js import (
    js_hypot,
    js_to_number,
    js_trim,
    js_words,
)
from app.config_generation.generators.sumo.network import (
    coordinate_offsets,
    is_sumo_net_xml,
    parse_network,
)
from app.config_generation.generators.sumo.routing import (
    SumoRoute,
    build_sumo_routes,
)
from app.scenario_format.content import read_scenario_content
from app.scenario_format.entities import Car

ROOT = Path(__file__).parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "config_generation" / "sumo"
TOWN01 = (
    ROOT / "app" / "config_generation" / "data" / "sumo_networks" / "Town01.net.xml"
)
TOWN01_OFFSETS = Point(212.0030762188958, -123.08861225209964)
NO_OFFSETS = Point(0, 0)

NET_XML = """<?xml version="1.0" encoding="UTF-8"?>
<net>
  <location netOffset="100.0,200.0"/>
  <edge id="edge-a">
    <lane id="edge-a_0" index="0" length="10" shape="100,200 110,200"/>
  </edge>
  <edge id="edge-b">
    <lane id="edge-b_0" index="0" length="10" shape="110,200 120,200"/>
  </edge>
  <edge id="edge-c">
    <lane id="edge-c_0" index="0" length="10" shape="120,200 130,200"/>
  </edge>
  <connection from="edge-a" to="edge-b" fromLane="0" toLane="0"/>
  <connection from="edge-b" to="edge-c" fromLane="0" toLane="0"/>
</net>"""


def _net(*body: str, offset: str = "0,0") -> str:
    lines = "\n".join(f"  {line}" for line in body)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<net>\n'
        f'  <location netOffset="{offset}"/>\n{lines}\n</net>'
    )


def _car(destination: tuple[float, float] | None = (29, 0), **fields) -> Car:
    points = [{"x": destination[0], "y": destination[1], "z": 0}] if destination else []
    return Car.model_validate(
        {"id": "car-1", "x": 1, "y": 0, "z": 0, "points": points, **fields}
    )


def _routes(net_xml: str, *cars: Car, offsets: Point = NO_OFFSETS) -> list[SumoRoute]:
    return build_sumo_routes(parse_network(net_xml), cars, offsets)


def _route(net_xml: str, car: Car) -> SumoRoute:
    return _routes(net_xml, car)[0]


def _anchor(edge: str, lane: str, index: int, pos: float, distance: float):
    return RouteAnchor(edge, lane, index, pos, distance)


def _editor_json(route: SumoRoute) -> dict:
    """The route as JSON.stringify printed the editor's object."""
    result: dict = {"edges": route.edges}
    for key, anchor in (("depart", route.depart), ("arrival", route.arrival)):
        if anchor is not None:
            result[key] = {
                "edgeId": anchor.edge_id,
                "laneId": anchor.lane_id,
                "laneIndex": anchor.lane_index,
                "pos": anchor.pos,
                "distance": anchor.distance,
            }
    result["warnings"] = list(route.warnings)
    return result


def test_town01_routes_match_the_editor():
    blob = json.loads((FIXTURES / "town01.json").read_text())
    cars = read_scenario_content(blob).scenario_text[0].path
    expected = json.loads((FIXTURES / "town01.routes.json").read_text())

    routes = _routes(TOWN01.read_text(), *cars, offsets=TOWN01_OFFSETS)

    assert [_editor_json(route) for route in routes] == expected


def test_uses_opendrive_map_offsets_for_distinct_town01_vehicle_spawns():
    spawns_and_destinations = [
        ((-118.9, -107.47), (-88.59, 67.63)),
        ((-212.91, 118.92), (-125.35, -142.57)),
        ((13.93, 64.31), (-115.93, -40.82)),
        ((2.41, -3.5), (-125.44, -59.85)),
    ]
    cars = [
        _car(destination, x=spawn[0], y=spawn[1])
        for spawn, destination in spawns_and_destinations
    ]

    routes = _routes(TOWN01.read_text(), *cars, offsets=TOWN01_OFFSETS)

    assert [r.edges.split(" ")[0] for r in routes] == ["24", "13", "-10", "4"]
    assert [r.depart.edge_id for r in routes if r.depart] == ["24", "13", "-10", "4"]


def test_maps_carla_coordinates_and_fills_intermediate_sumo_edges():
    assert _route(NET_XML, _car()) == SumoRoute(
        "edge-a edge-b edge-c",
        _anchor("edge-a", "edge-a_0", 0, 1, 0),
        _anchor("edge-c", "edge-c_0", 0, 9, 0),
    )


def test_prefers_driving_lanes_over_sidewalk_geometry():
    network = _net(
        '<edge id="edge-a">',
        '  <lane id="edge-a_0" index="0" type="sidewalk" length="20" shape="0,0 20,0"/>',
        '  <lane id="edge-a_1" index="1" type="driving" length="20" shape="0,2 20,2"/>',
        "</edge>",
    )

    assert _route(network, _car((18, 0), x=2)) == SumoRoute(
        "edge-a",
        _anchor("edge-a", "edge-a_1", 1, 2, 2),
        _anchor("edge-a", "edge-a_1", 1, 18, 2),
    )


def test_uses_a_departure_lane_that_connects_to_the_next_route_edge():
    network = _net(
        '<edge id="edge-a">',
        '  <lane id="edge-a_0" index="0" type="driving" length="10" shape="0,0 10,0"/>',
        '  <lane id="edge-a_1" index="1" type="driving" length="10" shape="0,2 10,2"/>',
        "</edge>",
        '<edge id="edge-b">',
        '  <lane id="edge-b_0" index="0" type="driving" length="10" shape="10,0 20,0"/>',
        "</edge>",
        '<connection from="edge-a" to="edge-b" fromLane="1" toLane="0"/>',
    )

    assert _route(network, _car((19, 0))) == SumoRoute(
        "edge-a edge-b",
        _anchor("edge-a", "edge-a_1", 1, 1, 2),
        _anchor("edge-b", "edge-b_0", 0, 9, 0),
    )


def test_falls_back_to_default_positions_for_a_reversed_single_edge():
    assert _route(NET_XML, _car((2, 0), x=8)) == SumoRoute(
        "edge-a",
        warnings=("arrival is not ahead of departure on the single-edge route",),
    )


def test_warns_when_the_departure_is_too_far_from_the_route():
    route = _route(NET_XML, _car(y=15))

    assert route.depart is None
    assert route.warnings == ("precise departure lane/position is ambiguous",)


def test_anchors_a_manually_configured_route_from_the_vehicle_spawn():
    car = _car(None, sumo_edges="edge-a edge-b")

    assert _route(NET_XML, car) == SumoRoute(
        "edge-a edge-b", _anchor("edge-a", "edge-a_0", 0, 1, 0)
    )


def test_adds_endpoint_anchors_to_a_manual_edge_route_when_points_exist():
    car = _car(sumo_edges="edge-a edge-b edge-c")

    assert _route(NET_XML, car) == SumoRoute(
        "edge-a edge-b edge-c",
        _anchor("edge-a", "edge-a_0", 0, 1, 0),
        _anchor("edge-c", "edge-c_0", 0, 9, 0),
    )


def test_multiple_cars_with_manual_edges_and_no_points():
    first = _car(None, sumo_edges="edge-a edge-b")
    second = _car(None, id="car-2", sumo_edges="edge-b edge-c")

    routes = _routes(NET_XML, first, second)

    assert [r.edges for r in routes] == ["edge-a edge-b", "edge-b edge-c"]
    assert all(r.depart is not None for r in routes)


@pytest.mark.parametrize(
    ("lane", "pos"), [("best", 2), ("free", 3), ("first", 1), ("random", 4)]
)
def test_manual_edges_accept_depart_lane_keywords(lane, pos):
    car = _car(
        None, sumo_edges="edge-a edge-b", sumo_depart_lane=lane, sumo_depart_pos=pos
    )

    route = _route(NET_XML, car)

    assert route.edges == "edge-a edge-b"
    assert route.depart is not None


def test_manual_edges_with_a_static_stop_on_the_route():
    stop = {"lane": "edge-a_0", "startPos": 2, "endPos": 3, "duration": 10}

    route = _route(NET_XML, _car(None, sumo_edges="edge-a edge-b", sumo_stop=stop))

    assert (route.edges, route.warnings) == ("edge-a edge-b", ())


def test_equal_routes_are_chosen_by_the_editors_heap_order():
    # s leads to x, y and z of equal length; y and z both reach d. The editor's
    # heap pops z before y, so its route is "s z d" (checked with sumoNetwork.ts).
    lanes = [
        ("s", "0,0 10,0"),
        ("x", "10,0 20,10"),
        ("y", "10,0 20,0"),
        ("z", "10,0 20,-10"),
        ("d", "30,0 40,0"),
    ]
    edges = [
        f'<edge id="{e}"><lane id="{e}_0" index="0" length="10" shape="{s}"/></edge>'
        for e, s in lanes
    ]
    links = [("s", "x"), ("s", "y"), ("s", "z"), ("y", "d"), ("z", "d")]
    connections = [
        f'<connection from="{a}" to="{b}" fromLane="0" toLane="0"/>' for a, b in links
    ]

    route = _route(_net(*edges, *connections), _car((39, 0)))

    assert route.edges == "s z d"


def test_reports_disconnected_route_points():
    network = _net(
        '<edge id="a"><lane id="a_0" index="0" shape="0,0 10,0"/></edge>',
        '<edge id="b"><lane id="b_0" index="0" shape="20,0 30,0"/></edge>',
    )

    with pytest.raises(GenerationError, match="between edges a and b"):
        _route(network, _car((29, 0)))


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (
            {"sumo_edges": "edge-c"},
            "Vehicle car-1: its scene spawn is not on the first manual SUMO edge edge-c",
        ),
        (
            {"sumo_edges": "edge-a edge-b", "sumo_depart_lane": "4"},
            "departLane 4 is not a passenger driving lane on edge edge-a",
        ),
        (
            {"sumo_edges": "edge-a", "sumo_depart_lane": "5"},
            "departLane 5 is not a passenger driving lane on edge edge-a",
        ),
        (
            {"sumo_edges": "edge-a edge-b", "sumo_depart_lane": "unsupported"},
            'unsupported SUMO departLane "unsupported"',
        ),
        (
            {"sumo_edges": "edge-a edge-b", "sumo_depart_pos": -1},
            "departPos must be a non-negative number",
        ),
        (
            {"sumo_edges": "edge-a edge-b", "sumo_depart_pos": 100},
            "departPos 100 is outside edge edge-a (length 10.00)",
        ),
    ],
)
def test_rejects_invalid_departure_settings(fields, message):
    destination = (29, 0) if fields["sumo_edges"] == "edge-c" else None

    with pytest.raises(GenerationError, match=re.escape(message)) as error:
        _route(NET_XML, _car(destination, **fields))

    assert error.value.code == "sumo.vehicle_invalid"


def test_rejects_a_non_finite_depart_pos():
    car = _car(None, sumo_edges="edge-a edge-b").model_copy(
        update={"sumo_depart_pos": math.inf}
    )

    with pytest.raises(GenerationError, match="departPos must be a non-negative"):
        _route(NET_XML, car)


@pytest.mark.parametrize(
    ("stop", "message"),
    [
        (
            {"lane": "", "startPos": 1, "endPos": 2, "duration": 10},
            "Static stop is enabled but its Lane field is empty",
        ),
        (
            {"lane": "non-existent", "startPos": 1, "endPos": 2, "duration": 10},
            'stop lane "non-existent" is not a passenger driving lane',
        ),
        (
            {"lane": "edge-c_0", "startPos": 1, "endPos": 2, "duration": 10},
            'stop lane "edge-c_0" is not part of its route',
        ),
        (
            {"lane": "edge-a_0", "startPos": -1, "endPos": 2, "duration": 10},
            "stop positions must satisfy 0 <= startPos < endPos <= 10.00",
        ),
        (
            {"lane": "edge-a_0", "startPos": 1, "endPos": 2, "duration": -5},
            "stop duration must be a non-negative number",
        ),
    ],
)
def test_rejects_invalid_static_stops(stop, message):
    car = _car(None, sumo_edges="edge-a edge-b", sumo_stop=stop)

    with pytest.raises(GenerationError, match=re.escape(message)):
        _route(NET_XML, car)


def test_rejects_a_stop_behind_the_depart_position_on_the_same_edge():
    stop = {"lane": "edge-a_0", "startPos": 1, "endPos": 2, "duration": 10}
    car = _car(None, sumo_edges="edge-a edge-b", sumo_depart_pos=5, sumo_stop=stop)

    with pytest.raises(GenerationError, match="stop on edge-a_0 is behind departPos 5"):
        _route(NET_XML, car)


def test_rejects_automatic_routing_without_route_points():
    with pytest.raises(GenerationError, match="Vehicle car-1 has no route points"):
        _route(NET_XML, _car(None))


def test_labels_a_vehicle_without_id_by_its_sumo_id():
    car = Car.model_validate({"x": 1, "y": 0, "z": 0})

    with pytest.raises(GenerationError, match="Vehicle sumo0 has no route points"):
        _route(NET_XML, car)


def test_rejects_a_manual_route_starting_on_a_non_driving_lane():
    network = _net(
        '<edge id="edge-a">',
        '  <lane id="edge-a_0" index="0" type="sidewalk" length="10" shape="0,0 10,0"/>',
        "</edge>",
    )

    with pytest.raises(GenerationError, match="spawn is not on the first manual"):
        _route(network, _car(None, x=2, sumo_edges="edge-a"))


@pytest.mark.parametrize("disallow", ["passenger", "all"])
def test_rejects_a_network_without_passenger_lanes(disallow):
    network = _net(
        '<edge id="edge-a">',
        f'  <lane id="edge-a_0" index="0" length="10" shape="0,0 10,0" disallow="{disallow}"/>',
        "</edge>",
    )

    with pytest.raises(GenerationError, match="no passenger vehicle edges") as error:
        parse_network(network)

    assert error.value.code == "sumo.network_invalid"


@pytest.mark.parametrize(
    "lane",
    [
        'allow="bus"',  # an allow list without passenger
        'shape="0,0"',  # fewer than two points
        'index="1.5"',
        'id=""',
    ],
)
def test_skips_lanes_the_editor_skips(lane):
    attributes = {"id": "a_0", "index": "0", "shape": "0,0 10,0"}
    name, value = lane.split("=", 1)
    attributes[name] = value.strip('"')
    text = " ".join(f'{k}="{v}"' for k, v in attributes.items())

    with pytest.raises(GenerationError, match="no passenger vehicle edges"):
        parse_network(_net(f'<edge id="a"><lane {text}/></edge>'))


def test_reads_numbers_the_way_javascript_does():
    network = parse_network(
        _net(
            '<edge id="a"><lane id="a_0" index="" length="0x10" shape="0,0 1, 10,0"/></edge>',
            offset=" 0x10 , 1e1 ",
        )
    )

    lane = network.lanes[0]
    assert (lane.index, lane.length) == (0, 16)
    assert lane.shape == (Point(0, 0), Point(1, 0), Point(10, 0))
    assert network.offset == Point(16, 10)


def test_keeps_internal_edges_and_foreign_elements_out_of_the_graph():
    network = parse_network(
        _net(
            '<edge id=":j_0" function="internal"><lane id=":j_0_0" index="0" shape="0,0 1,0"/></edge>',
            '<edge id="a"><lane id="a_0" index="0" shape="0,0 10,0"/>'
            '<p:lane xmlns:p="urn:p" id="a_1" index="1" shape="0,2 10,2"/></edge>',
            '<p:edge xmlns:p="urn:p" id="b"><lane id="b_0" index="0" shape="0,0 1,0"/></p:edge>',
            '<connection from="a" to="missing" fromLane="0" toLane="0"/>',
        )
    )

    assert [lane.id for lane in network.lanes] == ["a_0"]
    assert network.successors == {"a": ()}
    assert network.connections == ()


@pytest.mark.parametrize(
    "text",
    [
        "not valid xml",
        "",
        '<net xmlns:p="urn:p"><q:edge/></net>',
        " <?xml version='1.0'?><net/>",
    ],
)
def test_rejects_invalid_xml(text):
    with pytest.raises(GenerationError, match="SUMO network contains invalid XML"):
        parse_network(text)


def test_refuses_a_doctype_before_expanding_entities():
    # The editor's DOMParser accepts a DOCTYPE; an uploaded file may not have one.
    text = '<!DOCTYPE net [<!ENTITY a "aaaa">]><net>&a;</net>'

    with pytest.raises(GenerationError, match="must not contain a DOCTYPE"):
        parse_network(text)


def test_rejects_an_invalid_net_offset():
    network = _net(
        '<edge id="edge-a"><lane id="edge-a_0" index="0" length="10" shape="0,0 10,0"/></edge>',
        offset="invalid,200",
    )

    with pytest.raises(
        GenerationError, match="Invalid SUMO coordinate pair: invalid,200"
    ):
        parse_network(network)


def test_coordinate_offsets_add_the_net_offset_to_the_map_offsets():
    assert coordinate_offsets(parse_network(NET_XML), Point(5, -30)) == Point(105, 170)


def test_coordinate_offsets_default_to_zero_without_a_net_offset():
    network = NET_XML.replace('<location netOffset="100.0,200.0"/>', "<location/>")

    assert parse_network(network).offset == Point(0, 0)


def test_net_offset_comes_from_the_first_location_in_any_namespace():
    network = NET_XML.replace(
        '<location netOffset="100.0,200.0"/>',
        '<p:location xmlns:p="urn:p" netOffset="7,8"/><location netOffset="1,2"/>',
    )

    assert parse_network(network).offset == Point(7, 8)


def test_a_parsed_network_is_cached():
    assert parse_network(NET_XML) is parse_network(NET_XML)


def test_recognizes_sumo_network_files():
    assert is_sumo_net_xml(NET_XML)
    assert not is_sumo_net_xml("not xml")
    assert not is_sumo_net_xml("<network/>")
    assert not is_sumo_net_xml("<net><broken></net>")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", 0),
        ("  12.5 ", 12.5),
        (".5", 0.5),
        ("5.", 5),
        ("-1e3", -1000),
        ("0x1F", 31),
        ("0b101", 5),
        ("0o17", 15),
        ("Infinity", math.inf),
        ("-Infinity", -math.inf),
        (chr(0xFEFF) + "7" + chr(0xA0), 7),
    ],
)
def test_js_to_number_parses_like_number(text, expected):
    assert js_to_number(text) == expected


@pytest.mark.parametrize(
    "text", ["inf", "nan", "1_0", "0x", "-0x1", "0b2", "1e", ".", chr(0x663), "12px"]
)
def test_js_to_number_rejects_what_number_rejects(text):
    assert math.isnan(js_to_number(text))


def test_javascript_whitespace_helpers():
    nbsp, bom, nel = chr(0xA0), chr(0xFEFF), chr(0x85)

    assert js_trim(f"{bom} a {nbsp}") == "a"
    assert js_trim(f"{nel}a") == f"{nel}a"  # not whitespace in JavaScript
    assert js_words(f" a{nbsp}b  c ") == ["a", "b", "c"]
    assert js_words(None) == []


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    # Math.hypot as printed by Node; math.hypot gives 5.608921464952063.
    [
        (3, 4, 5),
        (0.1, 0.2, 0.223606797749979),
        (5.5, 1.1, 5.608921464952064),
        (0, 0, 0),
    ],
)
def test_js_hypot_matches_v8(a, b, expected):
    assert js_hypot(a, b) == expected

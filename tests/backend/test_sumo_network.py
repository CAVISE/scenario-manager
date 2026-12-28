"""SUMO network parsing and routing."""

import re
from pathlib import Path

import pytest

from app.config_generation.generator import GenerationError
from app.config_generation.generators.sumo.anchors import RouteAnchor, lane_anchor
from app.config_generation.generators.sumo.geometry import Point, ShapeProjection
from app.config_generation.generators.sumo.network import (
    parse_network,
)
from app.config_generation.generators.sumo.routing import (
    SumoRoute,
    build_sumo_routes,
)
from app.scenario_format.entities import Car

FIXTURES = Path(__file__).parent / "fixtures" / "config_generation" / "sumo"
TOWN01 = FIXTURES / "Town01.net.xml"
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
    network = parse_network(net_xml)
    shift = Point(offsets.x + network.offset.x, offsets.y + network.offset.y)
    return build_sumo_routes(network, cars, shift)


def _route(net_xml: str, car: Car) -> SumoRoute:
    return _routes(net_xml, car)[0]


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
        RouteAnchor("edge-a", 0, 1),
        RouteAnchor("edge-c", 0, 9),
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
        RouteAnchor("edge-a", 1, 2),
        RouteAnchor("edge-a", 1, 18),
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
        RouteAnchor("edge-a", 1, 1),
        RouteAnchor("edge-b", 0, 9),
    )


def test_falls_back_to_default_positions_for_a_reversed_single_edge():
    assert _route(NET_XML, _car((2, 0), x=8)) == SumoRoute("edge-a")


def test_leaves_out_a_departure_too_far_from_the_route():
    assert _route(NET_XML, _car(y=15)).depart is None


def test_anchors_a_manually_configured_route_from_the_vehicle_spawn():
    car = _car(None, sumo_edges="edge-a edge-b")

    assert _route(NET_XML, car) == SumoRoute(
        "edge-a edge-b", RouteAnchor("edge-a", 0, 1)
    )


def test_adds_endpoint_anchors_to_a_manual_edge_route_when_points_exist():
    car = _car(sumo_edges="edge-a edge-b edge-c")

    assert _route(NET_XML, car) == SumoRoute(
        "edge-a edge-b edge-c",
        RouteAnchor("edge-a", 0, 1),
        RouteAnchor("edge-c", 0, 9),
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

    assert route.edges == "edge-a edge-b"


def test_equal_routes_are_chosen_by_edge_id():
    # s leads to x, y and z of equal length; y and z both reach d, and y comes
    # first, so the route is "s y d".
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

    assert route.edges == "s y d"


def test_reports_disconnected_route_points():
    network = _net(
        '<edge id="a"><lane id="a_0" index="0" length="10" shape="0,0 10,0"/></edge>',
        '<edge id="b"><lane id="b_0" index="0" length="10" shape="20,0 30,0"/></edge>',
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
            "departPos 100.0 is outside edge edge-a (length 10.00)",
        ),
    ],
)
def test_rejects_invalid_departure_settings(fields, message):
    destination = (29, 0) if fields["sumo_edges"] == "edge-c" else None

    with pytest.raises(GenerationError, match=re.escape(message)) as error:
        _route(NET_XML, _car(destination, **fields))

    assert error.value.code == "sumo.vehicle_invalid"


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


def test_rejects_manual_edges_cars_cannot_drive_on():
    network = _net(
        '<edge id="walk"><lane id="walk_0" index="0" type="sidewalk" length="10" shape="0,0 10,0"/></edge>',
        '<edge id="road"><lane id="road_0" index="0" length="10" shape="0,5 10,5"/></edge>',
    )

    with pytest.raises(
        GenerationError, match='route edge "walk" is not a passenger edge'
    ):
        _route(network, _car(None, x=2, sumo_edges="walk"))


def test_rejects_manual_edges_that_are_not_connected():
    with pytest.raises(GenerationError, match="edge-a and edge-c are not connected"):
        _route(
            NET_XML,
            _car(
                None,
                sumo_edges="edge-a edge-c",
                sumo_depart_lane="best",
                sumo_depart_pos=1,
            ),
        )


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


@pytest.mark.parametrize("attribute", ['allow="bus"', 'type="bicycle"'])
def test_skips_lanes_cars_cannot_drive_on(attribute):
    lane = f'<lane id="a_0" index="0" length="10" shape="0,0 10,0" {attribute}/>'

    with pytest.raises(GenerationError, match="no passenger vehicle edges"):
        parse_network(_net(f'<edge id="a">{lane}</edge>'))


def test_keeps_internal_edges_out_of_the_graph():
    network = parse_network(
        _net(
            '<edge id=":j_0" function="internal"><lane id=":j_0_0" index="0" length="1" shape="0,0 1,0"/></edge>',
            '<edge id="a"><lane id="a_0" index="0" length="10" shape="0,0 10,0"/></edge>',
            '<connection from="a" to=":j_0" fromLane="0" toLane="0"/>',
        )
    )

    assert [lane.id for lane in network.lanes] == ["a_0"]
    assert network.successors == {"a": ()}
    assert network.lane_links == {}


@pytest.mark.parametrize("text", ["not valid xml", ""])
def test_rejects_invalid_xml(text):
    with pytest.raises(GenerationError, match="SUMO network contains invalid XML"):
        parse_network(text)


def test_a_parsed_network_is_cached():
    assert parse_network(NET_XML) is parse_network(NET_XML)


def test_manual_edges_win_over_the_route_built_from_points():
    car = _car((29, 0), sumo_edges="edge-a edge-b")

    assert _route(NET_XML, car).edges == "edge-a edge-b"


def test_lanes_linked_only_by_their_shoulders_are_not_connected():
    shoulder = 'type="shoulder" disallow="all"'
    network = _net(
        '<edge id="a"><lane id="a_0" index="0" length="10" shape="0,0 10,0"/>'
        f'<lane id="a_1" index="1" length="10" shape="0,3 10,3" {shoulder}/></edge>',
        '<edge id="b"><lane id="b_0" index="0" length="10" shape="10,0 20,0"/>'
        f'<lane id="b_1" index="1" length="10" shape="10,3 20,3" {shoulder}/></edge>',
        '<connection from="a" to="b" fromLane="1" toLane="1"/>',
    )

    assert parse_network(network).successors == {"a": (), "b": ()}
    with pytest.raises(GenerationError, match="a and b are not connected"):
        _route(network, _car(None, sumo_edges="a b"))


def test_positions_on_very_short_lanes_stay_on_the_lane():
    network = parse_network(
        _net(
            '<edge id="a"><lane id="a_0" index="0" length="0.15" shape="0,0 0.15,0"/></edge>'
        )
    )

    anchor = lane_anchor(network.lanes[0], ShapeProjection(0.0, Point(1, 0), 0.0))

    assert anchor == RouteAnchor("a", 0, 0.0)

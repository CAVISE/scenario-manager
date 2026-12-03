"""The backend SUMO generator against the editor's sumo.ts.

Goldens: fixtures/config_generation/golden (the editor's generators on the
inputs in README.golden.ts.txt) and fixtures/config_generation/sumo (the
editor's code on town01.json with the bundled Town01 network).
"""

import json
from pathlib import Path

import pytest

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import GenerationError
from app.config_generation.generators.sumo.anchors import RouteAnchor
from app.config_generation.generators.sumo.files import (
    artifact_base_name,
    render_polygons,
    render_routes,
    render_sumocfg,
    sumo_net_filename,
)
from app.config_generation.generators.sumo.generator import SumoGenerator
from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.network import (
    coordinate_offsets,
    parse_network,
)
from app.config_generation.generators.sumo.routing import SumoRoute
from app.scenario_format.content import EditorMapOffsets, read_scenario_content
from app.scenario_format.entities import Building, Car
from app.scenario_format.settings import SimulationSettings

FIXTURES = Path(__file__).parent / "fixtures" / "config_generation"
GOLDEN = FIXTURES / "golden"
SUMO = FIXTURES / "sumo"
TOWN01 = (
    Path(__file__).parents[2]
    / "app"
    / "config_generation"
    / "data"
    / "sumo_networks"
    / "Town01.net.xml"
)
DEFAULTS = SimulationSettings()
NET_XML = """<?xml version="1.0" encoding="UTF-8"?>
<net>
  <location netOffset="100.0,200.0"/>
  <edge id="edge-a">
    <lane id="edge-a_0" index="0" length="10" shape="100,200 110,200"/>
  </edge>
</net>"""


def _settings(**sections: dict) -> SimulationSettings:
    return SimulationSettings.model_validate(sections)


def _car(**fields) -> Car:
    return Car.model_validate({"id": "car-1", "x": 0, "y": 0, "z": 0, **fields})


def _anchor(edge: str, index: int, pos: float) -> RouteAnchor:
    return RouteAnchor(edge, f"{edge}_{index}", index, pos, 0)


def _document(**fields) -> ScenarioDocument:
    return ScenarioDocument(sumo_network=NET_XML, **fields)


def _files(document: ScenarioDocument) -> dict[str, tuple[str, str]]:
    return {f.key: (f.name, f.content) for f in SumoGenerator().generate(document)}


def _town01_document() -> ScenarioDocument:
    blob = json.loads((SUMO / "town01.json").read_text())
    document = ScenarioDocument.from_content(read_scenario_content(blob))
    return document.model_copy(update={"sumo_network": TOWN01.read_text()})


# Goldens -------------------------------------------------------------------


def test_town01_files_match_the_editor():
    files = _files(_town01_document())

    assert files == {
        "config": ("town01_demo.sumocfg", (SUMO / "town01.sumocfg").read_text()),
        "routes": ("town01_demo.rou.xml", (SUMO / "town01.rou.xml").read_text()),
        "polygons": ("town01_demo.poly.xml", (SUMO / "town01.poly.xml").read_text()),
        "network": ("Town01.net.xml", TOWN01.read_text()),
    }


def test_default_config_matches_the_editor():
    files = _files(_document())

    assert files["config"] == (
        "scenario.sumocfg",
        (GOLDEN / "default.sumocfg").read_text(),
    )


def test_full_output_config_matches_the_editor_with_the_sanitized_name():
    # The editor took "My Run" from the download dialog; the backend writes
    # the scenario name with unsafe characters replaced.
    settings = _settings(
        sumo={"scenario_name": "My Run", "full_output": True},
        carla={"map": "Town01"},
    )
    expected = (GOLDEN / "full_output_named.sumocfg").read_text()

    config = render_sumocfg(settings, "Town01.net.xml", artifact_base_name("My Run"))

    assert config == expected.replace("./My Run.", "./My_Run.")


def test_sample_routes_match_the_editor():
    stop = {"lane": "e2_0", "startPos": 1, "endPos": 5.5, "duration": 10}
    cars = [
        _car(
            x=1.25,
            y=-2.5,
            sumo_edges="e1 e2",
            sumo_depart=1,
            sumo_vtype="vType_0",
            sumo_stop=stop,
        ),
        _car(id="c1", x=10, y=20, sumo_depart_lane="best", sumo_depart_pos=3),
    ]
    routes = {
        1: SumoRoute(
            "a b",
            RouteAnchor("a", "a_0", 0, 3.125, 0),
            RouteAnchor("b", "b_1", 1, 9.995, 0),
        )
    }

    xml = render_routes(DEFAULTS, cars, routes)

    assert xml == (GOLDEN / "sample.rou.xml").read_text()


def test_empty_routes_match_the_editor():
    assert render_routes(DEFAULTS, [], {}) == (GOLDEN / "empty.rou.xml").read_text()


def test_sample_polygons_match_the_editor():
    buildings = [
        Building(x=0.0078125, y=1, z=0, width=20, depth=10),
        Building(x=5, y=5, z=0, name="Tower"),
    ]

    xml = render_polygons(buildings, Point(100, 200))

    assert xml == (GOLDEN / "sample.poly.xml").read_text()


def test_empty_polygons_match_the_editor():
    assert render_polygons([], Point(0, 0)) == (GOLDEN / "empty.poly.xml").read_text()


def test_network_file_names_match_the_editor():
    maps = ["Town01", " maps/Town05.xodr ", "x.net.xml", "", "a/b.NET.XML"]

    names = "\n".join(sumo_net_filename(name) for name in maps)

    assert names == (GOLDEN / "net_filename.txt").read_text()


# sumo.test.ts --------------------------------------------------------------


def test_applies_opendrive_and_sumo_offsets_to_building_polygons():
    building = Building(x=10, y=20, z=0, width=20, depth=10, name="test-building")
    offsets = coordinate_offsets(parse_network(NET_XML), Point(5, -30))

    xml = render_polygons([building], offsets)

    assert (
        'shape="105.000000,185.000000 125.000000,185.000000 125.000000,195.000000'
        ' 105.000000,195.000000 105.000000,185.000000"'
    ) in xml


def test_uses_local_sumo_artifacts_named_after_the_scenario():
    settings = _settings(
        sumo={"scenario_name": "sm_poc_town01"}, carla={"map": "Town01"}
    )

    files = _files(_document(settings=settings))

    name, config = files["config"]
    assert name == "sm_poc_town01.sumocfg"
    assert '<net-file value="./Town01.net.xml"/>' in config
    assert '<route-files value="./sm_poc_town01.rou.xml"/>' in config
    assert '<additional-files value="./sm_poc_town01.poly.xml"/>' in config
    assert files["routes"][0] == "sm_poc_town01.rou.xml"
    assert files["polygons"][0] == "sm_poc_town01.poly.xml"


def test_writes_the_route_edges_stored_on_each_vehicle():
    xml = render_routes(DEFAULTS, [_car(sumo_edges="27 26 -35.0.00")], {})

    assert '<route edges="27 26 -35.0.00"/>' in xml


def test_sorts_vehicles_by_departure_time_keeping_their_sumo_ids():
    cars = [
        _car(sumo_edges="edge-a", sumo_depart=0.1),
        _car(sumo_edges="edge-b", sumo_depart=0.05),
        _car(sumo_edges="edge-c", sumo_depart=0.05),
    ]

    xml = render_routes(DEFAULTS, cars, {})

    positions = [xml.index(f'<vehicle id="sumo{i}"') for i in range(3)]
    assert positions[1] < positions[2] < positions[0]
    assert '<route edges="edge-a"/>' in xml[positions[0] :]


def test_writes_generated_edge_routes_without_a_manual_override():
    route = SumoRoute(
        "edge-a edge-b edge-c",
        _anchor("edge-a", 1, 12.345),
        _anchor("edge-c", 0, 8.765),
    )

    xml = render_routes(DEFAULTS, [_car()], {0: route})

    assert '<route edges="edge-a edge-b edge-c"/>' in xml
    assert 'departLane="1" departPos="12.35" arrivalLane="0" arrivalPos="8.77"' in xml


def test_keeps_manual_edges_over_generated_routes():
    car = _car(sumo_edges="manual-a manual-b")

    xml = render_routes(DEFAULTS, [car], {0: SumoRoute("generated-a generated-b")})

    assert '<route edges="manual-a manual-b"/>' in xml
    assert "generated-a" not in xml


def test_keeps_manual_departure_values_over_generated_anchors():
    car = _car(sumo_depart_lane="best", sumo_depart_pos=42)
    route = SumoRoute("edge-a edge-b", _anchor("edge-a", 1, 12.345))

    xml = render_routes(DEFAULTS, [car], {0: route})

    assert 'departLane="best" departPos="42"' in xml
    assert 'departLane="1"' not in xml


def test_drops_generated_anchors_when_manual_edges_are_spaced_differently():
    car = _car(sumo_edges=" a  b ")
    route = SumoRoute("a b", _anchor("a", 0, 1), _anchor("b", 0, 2))

    xml = render_routes(DEFAULTS, [car], {0: route})

    assert (
        '<vehicle id="sumo0" maxSpeed="16.665" depart="0.05" departSpeed="0.00">' in xml
    )
    assert '<route edges="a  b"/>' in xml


@pytest.mark.parametrize(
    ("stop", "message"),
    [
        (
            {"lane": " ", "startPos": 1, "endPos": 2, "duration": 10},
            "Vehicle sumo0: Static stop is enabled but its Lane field is empty",
        ),
        (
            {"lane": "a_0", "startPos": 2, "endPos": 2, "duration": 10},
            "Vehicle sumo0: stop positions must satisfy 0 <= startPos < endPos",
        ),
        (
            {"lane": "a_0", "startPos": 1, "endPos": 2, "duration": -1},
            "Vehicle sumo0: stop duration must be a non-negative number",
        ),
    ],
)
def test_rejects_an_invalid_static_stop(stop, message):
    car = _car(sumo_edges="a", sumo_stop=stop)

    with pytest.raises(GenerationError) as error:
        render_routes(DEFAULTS, [car], {})

    assert (str(error.value), error.value.code) == (message, "sumo.vehicle_invalid")


def test_does_not_silently_export_a_vehicle_with_an_empty_route():
    with pytest.raises(GenerationError, match="Vehicle car-1 has no SUMO route"):
        render_routes(DEFAULTS, [_car(opencda_name="")], {})


# Backend behaviour ---------------------------------------------------------


def test_declares_its_files_in_order():
    generator = SumoGenerator()

    files = generator.generate(_document())

    assert [f.key for f in files] == [spec.key for spec in generator.files]
    assert [f.key for f in files] == ["config", "routes", "polygons", "network"]
    assert {f.media_type for f in files} == {"application/xml"}


def test_network_keeps_its_content_under_the_map_file_name():
    files = _files(_document(settings=_settings(carla={"map": "Town01"})))

    assert files["network"] == ("Town01.net.xml", NET_XML)
    assert '<net-file value="./Town01.net.xml"/>' in files["config"][1]


@pytest.mark.parametrize(
    ("name", "base"),
    [
        ("scenario", "scenario"),
        (" My Run/../v2 ", "My_Run_v2"),
        ('a&b"<c>', "a_b_c_"),
        ("route_1-final", "route_1-final"),
        ("Town сцена", "Town_"),
        ("сцена", "scenario"),
        ("", "scenario"),
    ],
)
def test_file_names_are_sanitized_scenario_names(name, base):
    assert artifact_base_name(name) == base


def test_escapes_attribute_values_the_editor_wrote_raw():
    vtype = {
        "id": 'v"1',
        "minGap": 2,
        "tau": 0.4,
        "vClass": "passenger",
        "carFollowModel": "IDM<x>",
        "speedFactor": "normc(1&2)",
    }
    settings = _settings(sumo={"vtypes": [vtype]})
    car = _car(sumo_edges="a", sumo_vtype='v"1', sumo_depart_lane="<free>")

    xml = render_routes(settings, [car], {})

    assert (
        '<vType id="v&quot;1" minGap="2" tau="0.4" vClass="passenger"'
        ' carFollowModel="IDM&lt;x&gt;" speedFactor="normc(1&amp;2)"/>'
    ) in xml
    assert 'type="v&quot;1"' in xml
    assert 'departLane="&lt;free&gt;"' in xml
    polygon = render_polygons([Building(x=0, y=0, z=0, name='A "&" B')], Point(0, 0))
    assert 'id="A &quot;&amp;&quot; B"' in polygon


def test_requires_the_sumo_network():
    document = ScenarioDocument()

    with pytest.raises(GenerationError) as error:
        SumoGenerator().generate(document)

    assert error.value.code == "sumo.network_missing"
    assert "SUMO network Town03.net.xml is unavailable" in str(error.value)


def test_reports_an_invalid_network():
    network = "not valid xml"

    with pytest.raises(GenerationError) as error:
        SumoGenerator().generate(ScenarioDocument(sumo_network=network))

    assert (str(error.value), error.value.code) == (
        "SUMO network contains invalid XML",
        "sumo.network_invalid",
    )


@pytest.mark.parametrize(
    "scene",
    [
        {"cars": (_car(points=[{"x": 29, "y": 0, "z": 0}]),)},
        {"buildings": (Building(x=0, y=0, z=0),)},
    ],
)
def test_requires_map_offsets_to_place_vehicles_and_buildings(scene):
    with pytest.raises(GenerationError) as error:
        SumoGenerator().generate(_document(**scene))

    assert error.value.code == "sumo.map_offsets_missing"


def test_an_empty_scene_needs_no_map_offsets():
    files = _files(_document())

    assert files["routes"][1] == (GOLDEN / "empty.rou.xml").read_text()
    assert files["polygons"][1] == (GOLDEN / "empty.poly.xml").read_text()


def test_routes_vehicles_on_the_scenario_network():
    car = _car(x=1, points=[{"x": 9, "y": 0, "z": 0}])
    document = _document(
        cars=(car,),
        map_offsets=EditorMapOffsets(x=0, y=0),
        buildings=(Building(x=0, y=0, z=0),),
    )

    files = _files(document)

    assert (
        '<vehicle id="sumo0" maxSpeed="16.665" depart="0.05" departLane="0"'
        ' departPos="1.00" arrivalLane="0" arrivalPos="9.00" departSpeed="0.00">'
    ) in files["routes"][1]
    assert 'shape="90.000000,190.000000 ' in files["polygons"][1]

import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.scenario_format.content import prepare_scenario_blob, read_scenario_content
from app.scenario_format.settings import SimulationSettings

FIXTURES = Path(__file__).parent / "fixtures" / "scenario_format"
LEGACY_CAR = {
    "x": 1.5,
    "y": -2,
    "z": 0.3,
    "model": "vehicle.audi.a2",
    "color": 0xF0,
    "scale": 1,
    "rotation": 90,
    "selected": False,
    "opencda_max_speed": 30,
    "opencda_v2x_enabled": True,
    "opencda_v2x_communication_range": None,
    "sumo_edges": "e1 e2",
    "points": [{"id": 0, "x": 5, "y": 6, "z": 0}],
    "lidars": [{"x": 0, "y": 0, "z": 2, "rotation": 0, "range": 70, "channels": 64}],
}
LEGACY_RSU = {
    "model": "traffic-light",
    "x": 1,
    "y": 2,
    "z": 3,
    "tx_power": 20,
    "scenario": None,
    "opencda_id": 7,
    "opencda_lidar_range": 80,
    "opencda_camera_positions": [[1, 0, 2, 0]],
}


def _current(*groups, **extra):
    return {"format_version": 2, "scenario_text": list(groups), **extra}


def _car(**fields):
    return {"vehicle": "car", "path": [{"x": 0, "y": 0, "z": 0, **fields}]}


def test_settings_defaults_match_the_editor():
    editor = json.loads((FIXTURES / "editor_default_settings.json").read_text())

    assert SimulationSettings().model_dump(mode="json", exclude_none=True) == editor


def test_settings_keep_partial_sections_and_fill_the_rest():
    settings = SimulationSettings.model_validate(
        {"opencda": {"max_speed": 30, "local_planner": {"debug": False}}}
    )

    assert settings.opencda.max_speed == 30
    assert settings.opencda.local_planner.debug is False
    assert settings.opencda.local_planner.buffer_size == 12


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("Town05", "Town05"),
        ("  Town01 ", "Town01"),
        ("town10", "Town10HD"),
        ("strogino-valid-20261029", "strogino-valid-20261029"),
        ("Atlantis", "Town03"),
        (5, "Town03"),
    ],
)
def test_carla_map_is_normalized_like_the_editor(given, expected):
    assert (
        SimulationSettings.model_validate({"carla": {"map": given}}).carla.map
        == expected
    )


def test_legacy_setting_values_are_upgraded():
    settings = SimulationSettings.model_validate(
        {
            "omnet": {"protocol": "DSRC"},
            "opencda": {"bg_spawn_range": {"z_min": 2, "z_max": 9, "x_max": 100}},
        }
    )

    assert settings.omnet.protocol == "ITS-G5"
    assert settings.opencda.bg_spawn_range.x_step == 2
    assert settings.opencda.bg_spawn_range.y_step == 9


def test_attacks_keep_key_order_and_normalize_stages():
    settings = SimulationSettings.model_validate(
        {
            "attacks": [
                {"name": "a", "stages": [[{"type": "SPOOFER"}], "junk"], "targets": {}},
                {"name": "b", "requirements": {}},
            ]
        }
    )

    first, second = settings.attacks
    assert list(first) == ["name", "stages", "targets"]
    assert first["stages"] == [{"type": "spoofer"}]
    assert list(second) == ["name", "requirements", "stages"]


@pytest.mark.parametrize(
    "settings",
    [
        {"opencda": {"max_speed": None}},
        {"opencda": {"max_speed": math.inf}},
        {"carla": {"client_port": 0}},
        {"capi": {"address": "tcp://a\n[General]"}},
        {"attacks": [{"stages": []}]},
        {"attacks": [{"name": "a", "params": {"x": math.nan}}]},
    ],
)
def test_invalid_settings_are_rejected(settings):
    with pytest.raises(ValidationError):
        SimulationSettings.model_validate(settings)


def test_legacy_scenario_is_read_in_the_editor_shape():
    blob = {
        "scenario_text": [
            {"vehicle": "car", "path": [LEGACY_CAR]},
            {"vehicle": "RSU", "path": [LEGACY_RSU]},
            {"vehicle": "building", "path": [{"id": "b", "x": 0, "y": 0, "z": 0}]},
            {"vehicle": "pedestrian", "path": [{"x": 0, "y": 0, "z": 0}]},
        ]
    }

    content = read_scenario_content(blob)
    cars, rsus, buildings, pedestrians = (group.path for group in content.scenario_text)

    (car,) = cars
    assert car.color == "0000f0"
    assert car.rotation == pytest.approx(90 / 57.32)
    assert car.opencda_max_speed == 30
    assert car.opencda_v2x is not None and car.opencda_v2x.enabled is True
    assert [(p.x, p.y) for p in car.points] == [(5, 6)]
    assert car.lidars[0].range == 70
    assert car.lidars[0].rotation_frequency == 10
    (rsu,) = rsus
    assert rsu.model == "traffic-light"
    assert rsu.scenario == ""
    assert rsu.opencda_sensing is not None
    assert rsu.opencda_sensing.lidar_range == 80
    assert rsu.opencda_sensing.camera_positions == [(1, 0, 2, 0)]
    assert buildings[0].width == 20
    assert pedestrians[0].protocol == "DSRC"
    assert content.settings == SimulationSettings()


def test_reading_never_fails_on_damaged_content():
    blob = {
        "scenario_text": [
            {
                "vehicle": "car",
                "path": [{**LEGACY_CAR, "color": None, "model": 5}, {"x": 1}],
            },
            {"vehicle": "tree", "path": [{"x": 0, "y": 0, "z": 0}]},
            "junk",
        ],
        "settings": {"opencda": {"max_speed": "fast", "gone": 1}, "carla": {"seed": 3}},
    }

    content = read_scenario_content(blob)
    (car,) = content.scenario_text[0].path

    assert [group.vehicle for group in content.scenario_text] == ["car"]

    assert car.color == "00ff00"
    assert car.model == "car"
    assert content.settings.opencda.max_speed == 45
    assert content.settings.carla.seed == 3


@pytest.mark.parametrize("blob", [None, "text", 5, [], {}])
def test_reading_tolerates_any_blob(blob):
    assert read_scenario_content(blob).scenario_text == []


def test_legacy_save_is_stored_as_sent():
    raw = {"scenario_text": [{"vehicle": "car", "path": [LEGACY_CAR]}]}

    prepared = prepare_scenario_blob(raw)

    assert prepared.blob == raw
    assert prepared.warning is None


def test_legacy_save_without_settings_keeps_the_stored_ones():
    previous = {
        "scenario_text": [],
        "settings": {"sim_duration": 5},
        "map_offsets": {"x": 1, "y": 2},
    }

    prepared = prepare_scenario_blob(
        [{"vehicle": "car", "path": []}], previous=previous
    )

    assert prepared.blob["settings"]["sim_duration"] == 5
    assert prepared.blob["map_offsets"] == {"x": 1, "y": 2}


def test_unknown_setting_keys_are_dropped_with_a_warning():
    prepared = prepare_scenario_blob(
        _current(settings={"carla": {"seed": 3, "old_flag": True}, "stale": 1})
    )

    assert prepared.blob["settings"]["carla"]["seed"] == 3
    assert "old_flag" not in prepared.blob["settings"]["carla"]
    assert prepared.warning == (
        "Ignored unknown fields: settings.carla.old_flag, settings.stale"
    )


def test_current_save_drops_ui_keys_and_round_trips():
    prepared = prepare_scenario_blob(
        _current(
            _car(rotation=1.5, selected=True, opencda_sensing={"lidar_range": 60}),
            settings={"carla": {"map": "Town05"}},
            map_offsets={"x": 1.5, "y": -2},
        )
    )

    assert (
        prepared.warning == "Ignored unknown fields: scenario_text[0].path[0].selected"
    )
    content = read_scenario_content(json.loads(json.dumps(prepared.blob)))
    car = content.scenario_text[0].path[0]
    assert car.rotation == 1.5
    assert car.opencda_sensing.lidar_range == 60
    assert content.settings.carla.map == "Town05"
    assert content.map_offsets is not None and content.map_offsets.x == 1.5


@pytest.mark.parametrize(
    "group",
    [
        _car(color="red"),
        _car(opencda_name="a\nb"),
        _car(opencda_behavior_services=[{"type": "aim_server"}]),
        _car(opencda_max_speed=None, sumo_stop={"lane": "e"}),
        {"vehicle": "car", "path": [{"x": 0, "y": 0}]},
    ],
)
def test_current_save_rejects_invalid_objects(group):
    with pytest.raises(ValidationError):
        prepare_scenario_blob(_current(group))


def test_several_invalid_list_items_are_dropped_without_touching_valid_ones():
    car = {
        **LEGACY_CAR,
        "points": [
            {"x": 0, "y": None, "z": 0},
            {"x": 1, "y": None, "z": 0},
            {"x": 99, "y": 99, "z": 0},
        ],
    }
    rsu = {
        **LEGACY_RSU,
        "opencda_camera_positions": [[1, 2, 3], [4, 5, 6], [7, 8, 9, 10]],
    }
    blob = {
        "scenario_text": [
            {"vehicle": "car", "path": [car]},
            {"vehicle": "RSU", "path": [rsu]},
        ],
        "settings": {
            "sumo": {"scenario_name": "mine", "vtypes": [{"id": "a"}, {"id": "b"}]},
            "attacks": [{"name": "good"}, {"name": ""}],
        },
    }

    content = read_scenario_content(blob)
    (car_group, rsu_group) = content.scenario_text

    assert [(p.x, p.y) for p in car_group.path[0].points] == [(99, 99)]
    assert rsu_group.path[0].opencda_sensing.camera_positions == [(7, 8, 9, 10)]
    assert content.settings.sumo.scenario_name == "mine"
    assert content.settings.sumo.vtypes == []
    assert [attack["name"] for attack in content.settings.attacks] == ["good"]


@pytest.mark.parametrize(
    "car",
    [
        {**LEGACY_CAR, "lidars": 5, "points": True},
        {**LEGACY_CAR, "rotation": 10**400},
    ],
)
def test_odd_legacy_values_do_not_break_reading(car):
    content = read_scenario_content(
        {"scenario_text": [{"vehicle": "car", "path": [car]}]}
    )

    assert len(content.scenario_text[0].path) == 1


def test_reading_skips_groups_with_odd_types():
    blob = {"format_version": 2, "scenario_text": [{"vehicle": ["car"], "path": []}]}

    assert read_scenario_content(blob).scenario_text == []


def test_only_the_first_legacy_group_of_a_type_counts():
    group = {"vehicle": "car", "path": [LEGACY_CAR]}

    content = read_scenario_content({"scenario_text": [group, group]})

    assert len(content.scenario_text) == 1


def test_kept_settings_are_cleaned_leniently_and_silently():
    previous = {"settings": {"carla": {"client_port": 0, "seed": 3}, "gone": 1}}

    prepared = prepare_scenario_blob({"scenario_text": []}, previous=previous)

    assert prepared.blob["settings"]["carla"]["client_port"] == 2000
    assert prepared.blob["settings"]["carla"]["seed"] == 3
    assert prepared.warning is None


def test_unknown_keys_in_tagged_unions_are_dropped_with_a_warning():
    prepared = prepare_scenario_blob(
        _current(
            _car(opencda_behavior_services=[{"type": "aim_client", "extra": 1}]),
            junk=1,
        )
    )

    assert prepared.warning == (
        "Ignored unknown fields: "
        "scenario_text[0].path[0].opencda_behavior_services[0].extra, junk"
    )


@pytest.mark.parametrize(
    "settings",
    [
        {"carla": {"seed": 10**400}},
        {"max_ticks": 10001},
        {"carla": {"weather_override": {"fog\x7f": 1}}},
        {"attacks": [{"name": "a", "params": {"n": 2**60}}]},
    ],
)
def test_values_no_config_can_hold_are_refused(settings):
    with pytest.raises(ValidationError):
        SimulationSettings.model_validate(settings)


@pytest.mark.parametrize("name", ["r\ud800", "r\x85", "r￾"])
def test_names_with_characters_files_cannot_hold_are_refused(name):
    with pytest.raises(ValidationError):
        prepare_scenario_blob(
            _current(
                {"vehicle": "RSU", "path": [{"x": 0, "y": 0, "z": 0, "name": name}]}
            )
        )

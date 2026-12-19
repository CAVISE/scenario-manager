import obstore
import pytest
import yaml
from pydantic import ValidationError

from app.config_generation.generators.opencda.generator import OpenCdaGenerator
from app.maps.files import MapFiles
from app.schemas import RunRequest
from app.services.scenario_documents import RevisionMismatchError
from app.services.scenario_run_planner import ScenarioRunPlanner

OPENDRIVE = (
    "<OpenDRIVE><road><planView>"
    '<geometry x="10" y="-4"/><geometry x="20" y="-8"/>'
    "</planView></road></OpenDRIVE>"
)
CAR = {"x": 1, "y": 2, "z": 0, "points": [{"x": 5, "y": 6, "z": 0}]}


@pytest.fixture
def planner(fake_scenario_reader, store):
    def build(map_name="Town05", opendrive=None, **blob) -> ScenarioRunPlanner:
        content = {
            "format_version": 2,
            "scenario_text": [{"vehicle": "car", "path": [CAR]}],
            **blob,
        }
        reader = fake_scenario_reader(
            content, revision=4, map_name=map_name, opendrive=opendrive
        )
        return ScenarioRunPlanner(reader, OpenCdaGenerator(), MapFiles(store))

    return build


def test_plan_is_a_valid_run_request_built_from_the_saved_revision(planner):
    plan = planner(settings={"attacks": [{"name": "a"}]}).plan("sc-1", 4)

    request = RunRequest.model_validate(plan.as_request())

    assert request.scenario_id == "sc-1"
    assert (request.scenario_name, request.map) == ("Saved", "Town05")
    assert request.attacks == [{"name": "a"}]
    config = yaml.safe_load(request.opencda_config_yaml)
    assert config["scenario"]["single_cav_list"][0]["destination"] == [5, 6, 0]
    assert request.scenario[0]["path"][0]["points"] == [{"x": 5, "y": 6, "z": 0}]


def test_run_needs_the_revision_the_user_saw(planner):
    with pytest.raises(RevisionMismatchError):
        planner().plan("sc-1", 3)


@pytest.mark.parametrize(
    ("requested", "saved", "expected"),
    [(50, 70, 50), (None, 70, 70), (None, None, 2000)],
)
def test_max_ticks_come_from_the_request_then_the_settings(
    planner, requested, saved, expected
):
    settings = {"max_ticks": saved} if saved else {}

    plan = planner(settings=settings).plan("sc-1", 4, max_ticks=requested)

    assert plan.max_ticks == expected


def test_saved_editor_offsets_are_sent_like_the_editor_sends_them(planner):
    plan = planner(map_offsets={"x": 1.5, "y": -2}, opendrive=OPENDRIVE).plan("sc-1", 4)

    assert plan.map_offsets == {"x": 1.5, "y": 2}


def test_offsets_are_computed_from_the_saved_opendrive_when_missing(planner):
    plan = planner(opendrive=OPENDRIVE).plan("sc-1", 4)

    assert plan.map_offsets == {"x": 15, "y": 6}


def test_a_custom_map_runs_on_the_saved_opendrive(planner):
    plan = planner(map_name="osm-area-valid-20261029", opendrive=OPENDRIVE).plan(
        "sc-1", 4
    )

    assert plan.xodr == OPENDRIVE


def test_a_builtin_carla_map_is_loaded_by_name(planner):
    assert planner(opendrive=OPENDRIVE).plan("sc-1", 4).xodr is None


def test_standard_map_without_opendrive_uses_the_runner_table(planner):
    plan = planner(map_name="Town01").plan("sc-1", 4)

    assert plan.map_offsets == {"x": 212.003, "y": 123.089}
    assert plan.xodr is None


@pytest.mark.parametrize(
    ("map_column", "settings_map", "expected"),
    [
        (None, "Town01", "Town01"),
        (None, "town10", "Town10HD"),
        (None, "Town99", "Town03"),
        (None, "Town01.xodr", "Town03"),
        ("Town02", "Town05", "Town02"),
    ],
)
def test_map_from_the_settings_is_checked_like_the_map_column(
    planner, map_column, settings_map, expected
):
    saved = planner(map_name=map_column, settings={"carla": {"map": settings_map}})

    plan = saved.plan("sc-1", 4)

    assert plan.map == expected
    assert yaml.safe_load(plan.opencda_config_yaml)["world"]["town"] == expected


def test_profile_map_runs_on_its_carla_opendrive_from_the_catalog(planner, store):
    obstore.put(store, "assets/maps/osm-area.xodr", b"<OpenDRIVE/>")

    plan = planner(map_name="osm-area.viewer", opendrive=OPENDRIVE).plan("sc-1", 4)

    assert (plan.map, plan.xodr) == ("osm-area", "<OpenDRIVE/>")


def test_draft_is_planned_from_what_the_editor_sent(planner):
    draft = {
        "format_version": 2,
        "scenario_text": [{"vehicle": "car", "path": [CAR]}],
        "settings": {"max_ticks": 70},
    }

    plan = planner().plan_draft(draft, "town10")

    assert (plan.scenario_id, plan.map, plan.max_ticks) == (None, "Town10HD", 70)
    assert plan.scenario[0]["path"][0]["points"] == [{"x": 5, "y": 6, "z": 0}]
    assert plan.xodr is None


def test_draft_a_save_would_refuse_is_refused(planner):
    draft = {"format_version": 2, "scenario_text": [], "settings": {"max_ticks": 0}}

    with pytest.raises(ValidationError):
        planner().plan_draft(draft, "Town01")

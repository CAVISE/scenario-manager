import asyncio
from unittest.mock import MagicMock

from sqlalchemy import select

from app.models import Scenario


def test_create_scenario_without_scenario_id(scenario_client, db_session):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "name_of_scenario": "No ID Scenario",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "success"
    generated_id = response.json()["scenario_id"]
    assert generated_id
    assert db_session.scalar(select(Scenario.scenario_id)) == generated_id
    assert scenario_client.get(f"/api/v1/scenarios/{generated_id}").status_code == 200


def test_update_scenario_with_none_fields(scenario_client):
    created = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "scenario_id": "sc-1",
            "name_of_scenario": "Original",
            "preview": "preview",
            "description": "annotation",
        },
    )
    assert created.status_code == 201

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "scenario_name": None,
            "preview": None,
            "annotation": None,
        },
    )

    assert response.status_code == 200
    scenario = scenario_client.get("/api/v1/scenarios/sc-1").json()
    assert scenario["name_of_scenario"] == "Original"
    assert scenario["preview"] is None
    assert scenario["annotation"] == "annotation"


def test_spawn_yaw_is_zero_when_coords_identical(open_cda_config_factory):
    from app.utils import yaml_to_runtime_scenario

    config = open_cda_config_factory()
    config["scenario"]["single_cav_list"][0]["spawn_position"] = [5, 5, 0, 0, 0, 0]
    config["scenario"]["single_cav_list"][0]["destination"] = [5, 5, 0]
    payload = {
        "map": "Town03",
        "scenario": [
            {
                "vehicle": "car",
                "path": [
                    {
                        "x": 5,
                        "y": 5,
                        "z": 0,
                        "points": [{"x": 5, "y": 5, "z": 0}],
                    }
                ],
            }
        ],
    }
    result, _, _ = yaml_to_runtime_scenario(config, payload)
    cav = result["scenario"]["single_cav_list"][0]
    assert cav["spawn_position"][4] == 0.0


def test_unknown_map_uses_zero_offset(open_cda_config_factory):
    from app.utils import yaml_to_runtime_scenario

    config = open_cda_config_factory()
    config["scenario"]["single_cav_list"][0]["spawn_position"] = [10, 20, 0, 0, 0, 0]
    payload = {
        "map": "UnknownMap",
        "scenario": [
            {"vehicle": "car", "path": [{"x": 10, "y": 20, "z": 0, "points": []}]}
        ],
    }
    result, _, _ = yaml_to_runtime_scenario(config, payload)
    cav = result["scenario"]["single_cav_list"][0]
    assert cav["spawn_position"][0] == 10
    assert cav["spawn_position"][1] == -20


def test_broadcast_state_skips_when_no_loop(caplog):
    import logging
    from app.routers import simulation as sim_module

    original_loop = sim_module._notifier._loop
    sim_module._notifier._loop = None

    try:
        with caplog.at_level(logging.WARNING, logger="app.routers.simulation"):
            sim_module._broadcast_state()
        assert "no event loop" in caplog.text
    finally:
        sim_module._notifier._loop = original_loop


def test_broadcast_state_skips_when_loop_closed(caplog):
    import logging
    from app.routers import simulation as sim_module

    closed_loop = asyncio.new_event_loop()
    closed_loop.close()

    original_loop = sim_module._notifier._loop
    sim_module._notifier._loop = closed_loop

    try:
        with caplog.at_level(logging.WARNING, logger="app.routers.simulation"):
            sim_module._broadcast_state()
        assert "no event loop" in caplog.text
    finally:
        sim_module._notifier._loop = original_loop


def test_broadcast_state_removes_dead_client(monkeypatch):
    from starlette.websockets import WebSocketState

    from app.routers import simulation as sim_module

    loop = asyncio.new_event_loop()
    dead_ws = MagicMock(application_state=WebSocketState.CONNECTED)

    async def failing_send(_):
        raise RuntimeError("connection closed")

    dead_ws.send_json = failing_send
    monkeypatch.setattr(
        sim_module,
        "_current_status_response",
        lambda: sim_module.SimulationStatusResponse(**sim_module.simulation_state),
    )
    scheduled = []
    schedule = asyncio.run_coroutine_threadsafe

    def track(coroutine, target_loop):
        future = schedule(coroutine, target_loop)
        scheduled.append(future)
        return future

    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", track)
    notifier = sim_module._notifier
    monkeypatch.setattr(notifier, "_loop", loop)
    notifier.subscribe_state(dead_ws)

    try:
        sim_module._broadcast_state()
        (future,) = scheduled
        loop.run_until_complete(asyncio.wrap_future(future, loop=loop))
        assert dead_ws not in notifier._state_clients
    finally:
        notifier.unsubscribe_state(dead_ws)
        loop.close()

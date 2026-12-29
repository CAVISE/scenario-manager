import json
import os
import types
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from app.routers import simulation
from app.run_results import MANIFEST_NAME, read_run_metadata


@pytest.fixture(autouse=True)
def result_environment(monkeypatch, tmp_path, saved_scenario):
    saved_scenario(scenario_id="city-1")
    settings = types.SimpleNamespace(
        eval_dir=tmp_path,
        eval_retention_days=7,
        base_dir=tmp_path,
        simulation_max_runtime_seconds=1,
    )
    monkeypatch.setattr(simulation, "get_settings", lambda: settings)
    monkeypatch.setattr("app.run_results.get_settings", lambda: settings)
    monkeypatch.setattr(
        simulation,
        "simulation_state",
        {
            "running": False,
            "status": "idle",
            "error": None,
            "map": None,
            "run_id": None,
            "tick": 0,
            "max_ticks": 0,
            "partial": False,
        },
    )
    monkeypatch.setattr(simulation, "_broadcast_state", MagicMock())
    monkeypatch.setattr(simulation, "_update_run_record", MagicMock())


def install_worker_response(monkeypatch, payload):
    class CompletedWorker:
        pid = 123
        returncode = 0

        def poll(self):
            return 0

    def launch(_input_path, result_path, progress_path):
        result_path.write_text(json.dumps(payload), encoding="utf-8")
        progress_path.write_text(
            json.dumps({"tick": 25, "max_ticks": 100}), encoding="utf-8"
        )
        return CompletedWorker()

    monkeypatch.setattr(simulation, "_launch_worker", launch)


def create_run(root, name, outcome=None):
    directory = root / name
    directory.mkdir()
    (directory / "plot.png").write_bytes(b"plot")
    if outcome is not None:
        (directory / MANIFEST_NAME).write_text(
            json.dumps(
                {
                    "outcome": outcome,
                    "tick": 25,
                    "max_ticks": 100,
                    "scenario_name": "Crossroad",
                    "scenario_id": "city-1",
                }
            )
        )
    return directory


def test_history_lists_complete_partial_and_legacy_runs(
    scenario_client, tmp_path, run_files
):
    for outcome in ("complete", "partial", "running", "failed"):
        create_run(tmp_path, outcome, outcome)
    create_run(tmp_path, "legacy")
    run_files.upload(tmp_path / "partial")
    response = scenario_client.get("/api/results")
    assert response.status_code == 200
    runs = {run["run_id"]: run for run in response.json()}
    assert set(runs) == {"complete", "partial", "legacy"}
    assert runs["partial"]["files_count"] == 1
    assert runs["partial"]["tick"] == 25
    assert runs["partial"]["scenario_id"] == "city-1"


@pytest.mark.parametrize("outcome", ["running", "failed"])
def test_unfinished_results_are_not_served(scenario_client, tmp_path, outcome):
    create_run(tmp_path, "run", outcome)
    assert scenario_client.get("/api/results/run").status_code == 404


def test_running_results_cannot_be_read_or_deleted(scenario_client, tmp_path):
    directory = create_run(tmp_path, "active", "partial")
    simulation.simulation_state.update(running=True, run_id="active")
    assert scenario_client.get("/api/results").json() == []
    assert scenario_client.get("/api/results/active").status_code == 409
    assert scenario_client.delete("/api/results/active").status_code == 409
    assert directory.exists()


def test_results_encode_special_characters_in_file_urls(
    scenario_client, tmp_path, run_files
):
    directory = create_run(tmp_path, "run", "complete")
    (directory / "vehicle #1.png").write_bytes(b"plot")
    run_files.upload(directory)
    response = scenario_client.get("/api/results/run")
    files = {file["filename"]: file["url"] for file in response.json()["files"]}
    assert files["vehicle #1.png"] == "/api/results/run/files/vehicle%20%231.png"
    assert MANIFEST_NAME not in files


def test_result_symlinks_cannot_escape_the_results_directory(scenario_client, tmp_path):
    outside = tmp_path.parent / "outside-result"
    outside.mkdir()
    (outside / "plot.png").write_bytes(b"keep")
    try:
        (tmp_path / "linked").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlinks are unavailable")
    assert scenario_client.get("/api/results").json() == []
    assert scenario_client.get("/api/results/linked").status_code == 400
    assert scenario_client.delete("/api/results/linked").status_code == 400
    assert (outside / "plot.png").read_bytes() == b"keep"


@pytest.mark.parametrize("partial", [False, True])
def test_completed_run_persists_its_outcome_and_progress(
    monkeypatch, tmp_path, partial
):
    install_worker_response(
        monkeypatch,
        {"result": {"tick": 30, "max_ticks": 100, "partial": partial}},
    )
    simulation.simulation_state.update(
        running=True, status="running", run_id="Town01_test"
    )
    simulation._run_with_state(
        {"scenario_id": "city-1", "scenario_name": "Crossroad"},
        {
            "map_name": "Town01",
            "current_time": "test",
            "max_ticks": 100,
        },
    )
    metadata = read_run_metadata(tmp_path / "Town01_test")
    assert metadata == {
        "outcome": "partial" if partial else "complete",
        "map": "Town01",
        "tick": 30,
        "max_ticks": 100,
        "scenario_id": "city-1",
        "scenario_name": "Crossroad",
    }
    assert simulation.simulation_state["status"] == "finished"
    assert simulation.simulation_state["running"] is False


def test_failed_run_retains_failure_metadata_and_error_status(monkeypatch, tmp_path):
    install_worker_response(monkeypatch, {"error": "CARLA crashed"})
    simulation.simulation_state.update(
        running=True, status="running", run_id="Town01_test"
    )
    simulation._run_with_state(
        {}, {"map_name": "Town01", "current_time": "test", "max_ticks": 100}
    )
    assert read_run_metadata(tmp_path / "Town01_test")["outcome"] == "failed"
    assert simulation.simulation_state["status"] == "error"
    assert simulation.simulation_state["error"] == "CARLA crashed"
    assert simulation.simulation_state["running"] is False


def test_upload_moves_public_files_and_keeps_run_state(
    tmp_path, run_files, run_file_repository
):
    directory = create_run(tmp_path, "run", "complete")
    (directory / "forensic.log").write_text("log")
    (directory / "worker_input.json").write_text("{}")
    (directory / "notes.csv").write_text("a,b")
    (directory / "link.png").symlink_to(directory / "plot.png")
    old = 1_700_000_000
    os.utime(directory, (old, old))

    assert run_files.upload(directory) == 2

    files = run_file_repository.list("run")
    assert [file.name for file in files] == ["forensic.log", "plot.png"]
    assert files[1].content_type == "image/png"
    assert run_files.read(files[1]) == b"plot"
    assert {path.name for path in directory.iterdir()} == {
        MANIFEST_NAME,
        "link.png",
        "notes.csv",
        "worker_input.json",
    }
    assert directory.stat().st_mtime == old


def test_result_files_are_served_from_storage(scenario_client, tmp_path, run_files):
    run_files.upload(create_run(tmp_path, "run", "complete"))

    response = scenario_client.get("/api/results/run/files/plot.png")

    assert response.status_code == 200
    assert response.content == b"plot"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["content-length"] == "4"
    assert scenario_client.get("/api/results/run/files/other.png").status_code == 404


def test_deleting_results_removes_their_files(
    scenario_client, tmp_path, run_files, run_file_repository
):
    directory = create_run(tmp_path, "run", "complete")
    run_files.upload(directory)
    file = run_file_repository.get("run", "plot.png")

    assert scenario_client.delete("/api/results/run").status_code == 200

    assert not directory.exists()
    assert run_file_repository.list("run") == []
    with pytest.raises(FileNotFoundError):
        run_files.read(file)


def test_expired_results_are_removed_from_storage(
    tmp_path, run_files, run_file_repository
):
    directory = create_run(tmp_path, "old", "complete")
    run_files.upload(directory)
    file = run_file_repository.get("old", "plot.png")
    run_files.upload(create_run(tmp_path, "new", "complete"))
    old = (datetime.now() - timedelta(days=8)).timestamp()
    os.utime(directory, (old, old))

    simulation.cleanup_old_results()

    assert run_file_repository.list("old") == []
    with pytest.raises(FileNotFoundError):
        run_files.read(file)
    assert [file.name for file in run_file_repository.list("new")] == ["plot.png"]


def test_upload_all_moves_only_finished_runs(tmp_path, run_files, run_file_repository):
    create_run(tmp_path, "done", "complete")
    create_run(tmp_path, "active", "running")

    run_files.upload_all(tmp_path)

    assert [file.name for file in run_file_repository.list("done")] == ["plot.png"]
    assert run_file_repository.list("active") == []
    assert (tmp_path / "active" / "plot.png").exists()

from pathlib import Path
from types import SimpleNamespace

from app.run_worker import DatabaseSimulationWorker
from app.services.simulation.contracts import QueuedSimulation
from app.services.simulation.execution import ExecutionResult


class _LifecycleSpy:
    def __init__(self, queued_run: QueuedSimulation) -> None:
        self.queued_run = queued_run
        self.completed: list[str] = []
        self.partial: list[str] = []
        self.failed: list[tuple[str, str]] = []

    def claim_next(self):
        queued_run, self.queued_run = self.queued_run, None  # type: ignore[assignment]
        return queued_run

    def get(self, _run_id):
        return SimpleNamespace(status="running")

    def mark_complete(self, run_id):
        self.completed.append(run_id)
        return True

    def mark_partial(self, run_id):
        self.partial.append(run_id)
        return True

    def mark_failed(self, run_id, error):
        self.failed.append((run_id, error))
        return True

    def recover_interrupted_runs(self):
        return 0


class _ExecutorStub:
    def __init__(self, result: ExecutionResult | Exception) -> None:
        self.result = result
        self.calls: list[str] = []

    def execute(self, run_id, *_args, **_kwargs):
        self.calls.append(run_id)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _settings(root: Path):
    return SimpleNamespace(
        eval_dir=root,
        base_dir=root,
        simulation_max_runtime_seconds=10,
        simulation_stop_grace_seconds=1,
        simulation_worker_poll_seconds=0.01,
    )


def _worker(monkeypatch, tmp_path, run_files, result):
    from app import run_results

    settings = _settings(tmp_path)
    monkeypatch.setattr(run_results, "get_settings", lambda: settings)
    run = QueuedSimulation(
        run_id="Town03_worker",
        map_name="Town03",
        scenario_raw={"scenario_id": "worker-contract"},
        params={"max_ticks": 12},
    )
    lifecycle = _LifecycleSpy(run)
    worker = DatabaseSimulationWorker(
        lifecycle, run_files, settings_factory=lambda: settings
    )
    executor = _ExecutorStub(result)
    worker._executor = executor  # type: ignore[assignment]
    (tmp_path / run.run_id).mkdir()
    (tmp_path / run.run_id / "forensic.log").write_text("log")
    return run, lifecycle, worker, executor


def test_database_worker_claims_and_completes_one_run(
    monkeypatch, tmp_path, run_files, run_file_repository
):
    result = ExecutionResult(tick=12, max_ticks=12, partial=False)
    run, lifecycle, worker, executor = _worker(monkeypatch, tmp_path, run_files, result)

    assert worker.run_once()
    assert not worker.run_once()
    assert executor.calls == [run.run_id]
    assert lifecycle.completed == [run.run_id]
    assert lifecycle.partial == []
    assert lifecycle.failed == []
    assert (tmp_path / run.run_id / "run_status.json").is_file()
    assert not (tmp_path / run.run_id / "forensic.log").exists()
    files = run_file_repository.list(run.run_id)
    assert [file.name for file in files] == ["forensic.log"]


def test_failed_run_still_moves_its_files(
    monkeypatch, tmp_path, run_files, run_file_repository
):
    error = RuntimeError("CARLA crashed")
    run, lifecycle, worker, _ = _worker(monkeypatch, tmp_path, run_files, error)

    assert worker.run_once()

    assert lifecycle.failed == [(run.run_id, "CARLA crashed")]
    files = run_file_repository.list(run.run_id)
    assert [file.name for file in files] == ["forensic.log"]


def test_run_completes_when_its_files_cannot_be_uploaded(monkeypatch, tmp_path):
    def upload(_directory):
        raise OSError("storage is down")

    result = ExecutionResult(tick=12, max_ticks=12, partial=False)
    broken = SimpleNamespace(upload=upload)
    run, lifecycle, worker, _ = _worker(monkeypatch, tmp_path, broken, result)

    assert worker.run_once()

    assert lifecycle.completed == [run.run_id]
    assert (tmp_path / run.run_id / "forensic.log").exists()


def test_worker_moves_files_left_on_disk_when_it_starts(
    monkeypatch, tmp_path, run_files, run_file_repository
):
    result = ExecutionResult(tick=12, max_ticks=12, partial=False)
    run, _, worker, _ = _worker(monkeypatch, tmp_path, run_files, result)
    worker.shutdown()

    worker.run_forever()

    files = run_file_repository.list(run.run_id)
    assert [file.name for file in files] == ["forensic.log"]

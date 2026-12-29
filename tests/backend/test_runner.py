import pytest

from app import runner
from app.config import get_settings


def test_a_run_writes_its_files_to_the_eval_dir(monkeypatch, tmp_path):
    settings = get_settings().model_copy(update={"eval_dir": tmp_path})
    monkeypatch.setattr(runner, "get_settings", lambda: settings)
    params = {
        "apply_ml": False,
        "record": False,
        "map_name": "Town01",
        "current_time": "t",
    }

    with pytest.raises(AttributeError):
        runner.run_scenario({}, params)

    assert (tmp_path / "Town01_t" / "forensic.log").is_file()

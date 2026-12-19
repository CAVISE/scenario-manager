from pathlib import Path

from app.config import get_settings
from app.database import SessionLocal
from app.run_results import read_run_metadata
from app.services.simulation.result_files import RunFiles
from app.storage import build_store

FINISHED_OUTCOMES = {"complete", "partial", "failed", "cancelled", "legacy"}


def upload_finished_runs(run_files: RunFiles, eval_dir: Path) -> None:
    for directory in sorted(eval_dir.iterdir()):
        if directory.is_dir() and not directory.is_symlink():
            if read_run_metadata(directory).get("outcome") in FINISHED_OUTCOMES:
                if count := run_files.upload(directory.name, directory):
                    print(f"{directory.name}: {count} files moved")


def main() -> None:
    settings = get_settings()
    upload_finished_runs(
        RunFiles(build_store(settings), SessionLocal), settings.eval_dir
    )


if __name__ == "__main__":
    main()

from app.config import get_settings
from app.database import SessionLocal
from app.services.simulation.repository import RunFileRepository
from app.services.simulation.run_files import RunFiles
from app.storage import build_store


def main() -> None:
    settings = get_settings()
    run_files = RunFiles(build_store(settings), RunFileRepository(SessionLocal))
    run_files.upload_all(settings.eval_dir)


if __name__ == "__main__":
    main()

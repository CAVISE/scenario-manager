import mimetypes
import os
from pathlib import Path

import obstore
from obstore.store import LocalStore, S3Store

from app.log_config import get_logger
from app.models import RunFile
from app.run_results import MANIFEST_NAME, read_run_metadata
from app.services.simulation.repository import RunFileRepository

INTERNAL_FILES = frozenset(
    {MANIFEST_NAME, "worker_input.json", "worker_result.json", "worker_progress.json"}
)
RESULT_SUFFIXES = frozenset({".png", ".txt", ".log", ".yaml", ".json"})
ACTIVE_OUTCOMES = frozenset({"queued", "running", "stopping"})

log = get_logger(__name__)


class RunFiles:
    def __init__(
        self, store: LocalStore | S3Store, repository: RunFileRepository
    ) -> None:
        self._store = store
        self._repository = repository

    def upload(self, directory: Path) -> int:
        paths = [
            path
            for path in directory.iterdir()
            if path.is_file()
            and not path.is_symlink()
            and path.name not in INTERNAL_FILES
            and path.suffix.lower() in RESULT_SUFFIXES
        ]
        stat = directory.stat()
        files = []
        for path in paths:
            key = f"results/{directory.name}/{path.name}"
            content_type, _ = mimetypes.guess_type(path.name)
            obstore.put(self._store, key, path)
            files.append(
                RunFile(
                    run_id=directory.name,
                    name=path.name,
                    key=key,
                    size=path.stat().st_size,
                    content_type=content_type or "application/octet-stream",
                )
            )
        self._repository.save(files)
        for path in paths:
            path.unlink()
        os.utime(directory, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        return len(paths)

    def upload_all(self, eval_dir: Path) -> None:
        for directory in eval_dir.glob("*"):
            if not directory.is_dir() or directory.is_symlink():
                continue
            if read_run_metadata(directory).get("outcome") in ACTIVE_OUTCOMES:
                continue
            try:
                if count := self.upload(directory):
                    log.info("Moved %d files of %s to storage", count, directory.name)
            except Exception:
                log.exception("Could not move files of %s to storage", directory.name)

    def read(self, file: RunFile) -> bytes:
        return obstore.get(self._store, file.key).bytes().to_bytes()

    def open(self, file: RunFile):
        return obstore.get(self._store, file.key)

    def delete(self, run_id: str) -> None:
        objects = obstore.list(self._store, f"results/{run_id}/").collect()
        obstore.delete(self._store, [item["path"] for item in objects])
        self._repository.delete(run_id)

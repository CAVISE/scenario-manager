import contextlib
import mimetypes
import os
from collections.abc import Callable
from pathlib import Path

import obstore
from obstore.store import LocalStore, S3Store
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RunFile
from app.services.simulation.results import public_result_files


class RunFiles:
    def __init__(
        self, store: LocalStore | S3Store, session_factory: Callable[[], Session]
    ) -> None:
        self._store = store
        self._session_factory = session_factory

    def upload(self, run_id: str, directory: Path) -> int:
        names = public_result_files(directory)
        modified = directory.stat()
        with self._session_factory() as session:
            for name in names:
                path = directory / name
                key = f"results/{run_id}/{name}"
                content_type = (
                    mimetypes.guess_type(name)[0] or "application/octet-stream"
                )
                obstore.put(self._store, key, path)
                session.merge(
                    RunFile(
                        run_id=run_id,
                        name=name,
                        key=key,
                        size=path.stat().st_size,
                        content_type=content_type,
                    )
                )
            session.commit()
        for name in names:
            (directory / name).unlink()
        os.utime(directory, ns=(modified.st_atime_ns, modified.st_mtime_ns))
        return len(names)

    def list(self, run_id: str) -> list[RunFile]:
        with self._session_factory() as session:
            return list(
                session.scalars(
                    select(RunFile)
                    .where(RunFile.run_id == run_id)
                    .order_by(RunFile.name)
                )
            )

    def counts(self) -> dict[str, int]:
        with self._session_factory() as session:
            rows = session.execute(
                select(RunFile.run_id, func.count()).group_by(RunFile.run_id)
            )
            return dict(rows.tuples().all())

    def get(self, run_id: str, name: str) -> RunFile | None:
        with self._session_factory() as session:
            return session.get(RunFile, (run_id, name))

    def read(self, file: RunFile) -> bytes:
        return obstore.get(self._store, file.key).bytes().to_bytes()

    async def open(self, file: RunFile):
        return await obstore.get_async(self._store, file.key)

    def delete(self, run_id: str) -> None:
        with self._session_factory() as session:
            for file in session.scalars(
                select(RunFile).where(RunFile.run_id == run_id)
            ):
                with contextlib.suppress(FileNotFoundError):
                    obstore.delete(self._store, file.key)
                session.delete(file)
            session.commit()

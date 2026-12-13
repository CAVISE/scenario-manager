import shutil
from pathlib import Path
from typing import BinaryIO

from app.storage.base import ArtifactStorage, check_key


class LocalStorage(ArtifactStorage):
    """Files in a folder on the backend's disk."""

    def __init__(self, root: Path):
        self._root = root

    def _path(self, key: str) -> Path:
        return self._root / check_key(key)

    def save(self, key: str, data: BinaryIO) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as file:
            shutil.copyfileobj(data, file)

    def open(self, key: str) -> BinaryIO:
        return self._path(key).open("rb")

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def download_url(self, key: str) -> None:
        check_key(key)
        return None

import re
from abc import ABC, abstractmethod
from typing import BinaryIO

_KEY = re.compile(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*")


def check_key(key: str) -> str:
    """A key is a relative path such as `results/<run_id>/charts.json`."""
    if not _KEY.fullmatch(key) or {".", ".."} & set(key.split("/")):
        raise ValueError(f"Invalid storage key: {key!r}")
    return key


class ArtifactStorage(ABC):
    """Files the backend keeps by key: maps, models and run results."""

    @abstractmethod
    def save(self, key: str, data: BinaryIO) -> None: ...

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Raises FileNotFoundError when there is no such file."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Does nothing when there is no such file."""

    @abstractmethod
    def download_url(self, key: str) -> str | None:
        """A link the browser can download the file from for a limited time,
        or None when the backend has to send the file itself."""

import re
from abc import ABC, abstractmethod
from typing import BinaryIO

_KEY = re.compile(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*")


def check_key(key: str) -> str:
    if not _KEY.fullmatch(key) or {".", ".."} & set(key.split("/")):
        raise ValueError(f"Invalid storage key: {key!r}")
    return key


class Storage(ABC):
    @abstractmethod
    def save(self, key: str, data: BinaryIO) -> None: ...

    @abstractmethod
    def open(self, key: str) -> BinaryIO: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def download_url(self, key: str) -> str | None: ...

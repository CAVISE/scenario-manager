from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from app.config_generation.document import ScenarioDocument


@dataclass(frozen=True)
class ConfigFileSpec:
    """A file a generator produces; `key` is stable, the file name may depend on settings."""

    key: str
    title: str


@dataclass(frozen=True)
class GeneratedFile:
    key: str
    name: str
    content: str
    media_type: str = "text/plain"

    def __post_init__(self) -> None:
        # The name ends up in a download header and a zip entry.
        if self.name in ("", ".", "..") or "/" in self.name or "\\" in self.name:
            raise ValueError(f"Unsafe config file name {self.name!r}")


class GenerationError(Exception):
    """The scenario cannot be turned into this config; the message is for the user."""

    def __init__(self, message: str, *, code: str = "generation.failed"):
        super().__init__(message)
        self.code = code


class ConfigGenerator(ABC):
    """Builds the files of one simulator from a saved scenario."""

    key: ClassVar[str]
    title: ClassVar[str]
    files: ClassVar[tuple[ConfigFileSpec, ...]]
    needs_map_offsets: ClassVar[bool] = False
    """Whether generate() may need map offsets computed from the saved OpenDRIVE
    (up to 32 MB) when the scenario was saved without them."""
    needs_sumo_network: ClassVar[bool] = False
    """Whether generate() reads document.sumo_network (filled in only on request)."""

    def generate_file(self, document: ScenarioDocument, key: str) -> GeneratedFile:
        """One of the files; override when it is cheaper than all of them."""
        return next(file for file in self.generate(document) if file.key == key)

    @abstractmethod
    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        """One GeneratedFile per entry of `files`, in the same order.

        Raises GenerationError when the scenario lacks what the config needs.
        """

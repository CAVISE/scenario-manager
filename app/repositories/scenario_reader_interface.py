from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StoredScenario:
    revision: int
    name: str
    map: str | None
    blob: Any
    """The parsed scenario_text, None when it is not valid JSON."""
    opendrive: str | None = None
    """The editor's OpenDRIVE text, when it was asked for."""


class IScenarioReader(ABC):
    """Read access to saved scenarios for config generation and runs.

    Kept separate from scenario editing so generation does not depend on how
    scenarios are written or versioned.
    """

    @abstractmethod
    def get(
        self,
        scenario_id: str,
        *,
        revision: int | None = None,
        with_opendrive: bool = False,
    ) -> StoredScenario | None:
        """The version numbered `revision`, the default version without one;
        `with_opendrive` also reads its OpenDRIVE (up to 40M characters) in
        the same query."""

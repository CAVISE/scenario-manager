"""SUMO networks shipped with the backend, one per editor map."""

from functools import cache
from pathlib import Path

BUILT_IN = Path(__file__).parent / "data" / "sumo_networks"


@cache
def built_in_sumo_network(editor_map: str) -> str | None:
    """The bundled .net.xml of the map (only Town01 for now)."""
    path = BUILT_IN / f"{editor_map}.net.xml"
    return path.read_text(encoding="utf-8") if path.is_file() else None

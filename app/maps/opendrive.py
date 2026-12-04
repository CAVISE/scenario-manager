"""Facts about an OpenDRIVE map that need the XML itself."""

import io
import math
import re
import xml.etree.ElementTree as ET

from app.scenario_format.base import EditorMapOffsets

_DOCTYPE = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)


class OpenDriveError(ValueError):
    pass


def editor_map_offsets(opendrive: str) -> EditorMapOffsets:
    """The offsets libOpenDRIVE subtracts when the editor centres the map.

    libOpenDRIVE (center_map: true) takes the running mean of every planView
    <geometry> x/y in document order; editor = OpenDRIVE - offset.
    """
    data = opendrive.encode()
    # Anywhere in the file: entity expansion can take gigabytes of memory.
    if _DOCTYPE.search(data):
        raise OpenDriveError("OpenDRIVE with a DOCTYPE or entities is not accepted")
    mean_x = mean_y = 0.0
    count = 0
    try:
        for _, element in ET.iterparse(io.BytesIO(data), events=("end",)):
            # libOpenDRIVE ignores namespaces.
            if element.tag.rpartition("}")[2] == "geometry":
                count += 1
                mean_x += (float(element.get("x") or 0) - mean_x) / count
                mean_y += (float(element.get("y") or 0) - mean_y) / count
            element.clear()
    except (ET.ParseError, ValueError) as exc:
        raise OpenDriveError(f"OpenDRIVE cannot be read: {exc}") from exc
    if not (math.isfinite(mean_x) and math.isfinite(mean_y)):
        raise OpenDriveError("OpenDRIVE geometry coordinates are out of range")
    return EditorMapOffsets(x=mean_x, y=mean_y)

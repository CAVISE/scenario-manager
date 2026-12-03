"""Facts about an OpenDRIVE map that need the XML itself."""

import hashlib
import io
import math
import re
import xml.etree.ElementTree as ET
from collections import OrderedDict
from threading import Lock

from app.scenario_format.content import EditorMapOffsets

_DOCTYPE = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)
_CACHE_SIZE = 16
_cache: OrderedDict[str, EditorMapOffsets] = OrderedDict()
_cache_lock = Lock()


class OpenDriveError(ValueError):
    pass


def editor_map_offsets(opendrive: str) -> EditorMapOffsets:
    """The offsets libOpenDRIVE subtracts when the editor centres the map.

    libOpenDRIVE (center_map: true) takes the running mean of every planView
    <geometry> x/y in document order; editor = OpenDRIVE - offset. Results are
    cached by content hash, since the same map is read for every run.
    """
    data = opendrive.encode()
    key = hashlib.sha256(data).hexdigest()
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    offsets = _compute(data)
    with _cache_lock:
        _cache[key] = offsets
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return offsets


def _compute(data: bytes) -> EditorMapOffsets:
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

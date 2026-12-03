"""Reads the elements of a user-supplied .net.xml that the routing needs.

The editor uses DOMParser: getElementsByTagName matches qualified names,
querySelector('location') matches the local name in any namespace, and
namespace errors make the document invalid. A DOCTYPE is refused before any
of it is processed, so entity expansion never happens.
"""

from dataclasses import dataclass, field
from xml.parsers import expat

from app.config_generation.generators.sumo.errors import network_error

INVALID_XML = "SUMO network contains invalid XML"
DOCTYPE_REFUSED = "SUMO network must not contain a DOCTYPE declaration"
_NAME_SEPARATOR = "\x01"  # cannot occur in XML 1.0 text

Attributes = dict[str, str]


@dataclass
class EdgeElement:
    attributes: Attributes
    lanes: list[Attributes] = field(default_factory=list)  # direct <lane> children


@dataclass
class NetXml:
    location: Attributes | None = None  # the first <location>
    edges: list[EdgeElement] = field(default_factory=list)
    connections: list[Attributes] = field(default_factory=list)


def read_net_xml(text: str) -> NetXml:
    reader = _Reader()
    parser = expat.ParserCreate(namespace_separator=_NAME_SEPARATOR)
    parser.namespace_prefixes = True
    parser.StartDoctypeDeclHandler = _refuse_doctype
    parser.EntityDeclHandler = _refuse_doctype
    parser.StartElementHandler = reader.start
    parser.EndElementHandler = reader.end
    try:
        parser.Parse(text, True)
    except expat.ExpatError:
        raise network_error(INVALID_XML) from None
    return reader.result


def _refuse_doctype(*_args: object) -> None:
    raise network_error(DOCTYPE_REFUSED)


def _names(name: str) -> tuple[str, str]:
    """Qualified and local name from expat's `[uri<sep>]local[<sep>prefix]`."""
    parts = name.split(_NAME_SEPARATOR)
    local = parts[1] if len(parts) > 1 else parts[0]
    return (f"{parts[2]}:{local}" if len(parts) == 3 else local), local


class _Reader:
    def __init__(self) -> None:
        self.result = NetXml()
        self._open_edges: list[EdgeElement | None] = []

    def start(self, name: str, attributes: Attributes) -> None:
        tag, local_name = _names(name)
        parent = self._open_edges[-1] if self._open_edges else None
        edge = None
        if tag == "lane" and parent is not None:
            parent.lanes.append(attributes)
        elif tag == "edge":
            edge = EdgeElement(attributes)
            self.result.edges.append(edge)
        elif local_name == "location" and self.result.location is None:
            self.result.location = attributes
        elif tag == "connection":
            self.result.connections.append(attributes)
        self._open_edges.append(edge)

    def end(self, _name: str) -> None:
        self._open_edges.pop()

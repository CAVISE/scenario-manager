"""SUMO config, routes, polygons and network, ported from the editor's
exporters/ui/sumo.ts and sumoNetwork.ts.

The network is converted from the scenario's saved OpenDRIVE map by
netconvert; routes come from it exactly as the editor built them. Deliberate
differences: file names come from settings.sumo.scenario_name (sanitized),
attribute values are escaped, a DOCTYPE in the network is refused, and map
offsets are required only when a vehicle or building needs them.
"""

from collections.abc import Callable

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
    GenerationError,
)
from app.config_generation.generators.sumo.errors import (
    MAP_OFFSETS_MISSING,
    NETWORK_MISSING,
)
from app.config_generation.generators.sumo.files import (
    artifact_base_name,
    render_polygons,
    render_routes,
    render_sumocfg,
    sumo_net_filename,
)
from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.netconvert import network_from_opendrive
from app.config_generation.generators.sumo.network import (
    SumoNetwork,
    coordinate_offsets,
    parse_network,
)
from app.config_generation.generators.sumo.routing import build_sumo_routes
from app.maps.catalog import has_own_carla_opendrive

XML = "application/xml"


class SumoGenerator(ConfigGenerator):
    key = "sumo"
    title = "SUMO"
    files = (
        ConfigFileSpec("config", "SUMO config"),
        ConfigFileSpec("routes", "Routes"),
        ConfigFileSpec("polygons", "Polygons"),
        ConfigFileSpec("network", "Network"),
    )
    needs_map_offsets = True
    needs_opendrive = True

    def __init__(
        self, network_of_map: Callable[[str], str] = network_from_opendrive
    ) -> None:
        """`network_of_map` turns an OpenDRIVE text into a .net.xml text."""
        self._network_of_map = network_of_map

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        return [self.generate_file(document, spec.key) for spec in self.files]

    def generate_file(self, document: ScenarioDocument, key: str) -> GeneratedFile:
        """Each file needs only what it uses: the config needs no network,
        the network no routing, as in the editor's separate exports."""
        net_file = sumo_net_filename(document.map)
        base = artifact_base_name(document.settings.sumo.scenario_name)
        if key == "config":
            config = render_sumocfg(document.settings, net_file, base)
            return GeneratedFile("config", f"{base}.sumocfg", config, XML)
        net_xml = self._network_text(document)
        if key == "network":
            return GeneratedFile("network", net_file, net_xml, XML)
        network = parse_network(net_xml)
        if key == "routes":
            routes = _routes(document, network)
            return GeneratedFile("routes", f"{base}.rou.xml", routes, XML)
        polygons = _polygons(document, network)
        return GeneratedFile("polygons", f"{base}.poly.xml", polygons, XML)

    def _network_text(self, document: ScenarioDocument) -> str:
        if has_own_carla_opendrive(document.map):
            raise GenerationError(
                f"CARLA loads {document.map} from its own OpenDRIVE file, which the"
                " backend does not have, so the SUMO network cannot be built",
                code=NETWORK_MISSING,
            )
        if not document.opendrive:
            raise GenerationError(
                "The scenario has no saved OpenDRIVE map to build the SUMO network"
                " from; open it in the editor and save it",
                code=NETWORK_MISSING,
            )
        return self._network_of_map(document.opendrive)


def _map_offsets(document: ScenarioDocument) -> Point:
    offsets = document.map_offsets
    if offsets is None:
        raise GenerationError(
            f"OpenDRIVE map offsets of {document.map} are unavailable;"
            " open the scenario in the editor and save it once the map has loaded",
            code=MAP_OFFSETS_MISSING,
        )
    return Point(offsets.x, offsets.y)


def _routes(document: ScenarioDocument, network: SumoNetwork) -> str:
    routes = []
    if document.cars:
        routes = build_sumo_routes(network, document.cars, _map_offsets(document))
    return render_routes(document.settings, document.cars, routes)


def _polygons(document: ScenarioDocument, network: SumoNetwork) -> str:
    offsets = Point(0.0, 0.0)
    if document.buildings:
        offsets = coordinate_offsets(network, _map_offsets(document))
    return render_polygons(document.buildings, offsets)

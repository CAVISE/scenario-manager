"""SUMO config, routes, polygons and network, ported from the editor's
exporters/ui/sumo.ts and sumoNetwork.ts.

Routes come from the scenario's SUMO network exactly as the editor builds
them. Deliberate differences: file names come from settings.sumo.scenario_name
(sanitized), attribute values are escaped, a DOCTYPE in the network is
refused, and map offsets are required only when a vehicle or building needs
them.
"""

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
    NETWORK_NOT_FOUND,
)
from app.config_generation.generators.sumo.files import (
    artifact_base_name,
    render_polygons,
    render_routes,
    render_sumocfg,
    sumo_net_filename,
)
from app.config_generation.generators.sumo.geometry import Point
from app.config_generation.generators.sumo.network import (
    SumoNetwork,
    coordinate_offsets,
    parse_network,
)
from app.config_generation.generators.sumo.routing import build_sumo_routes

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
    needs_sumo_network = True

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
        net_xml = _network_text(document, net_file)
        if key == "network":
            return GeneratedFile("network", net_file, net_xml, XML)
        network = parse_network(net_xml)
        if key == "routes":
            routes = _routes(document, network)
            return GeneratedFile("routes", f"{base}.rou.xml", routes, XML)
        polygons = _polygons(document, network)
        return GeneratedFile("polygons", f"{base}.poly.xml", polygons, XML)


def _network_text(document: ScenarioDocument, net_file: str) -> str:
    if document.sumo_network is not None:
        return document.sumo_network
    uploaded = document.settings.sumo.network
    if uploaded is not None:
        raise GenerationError(
            f"Uploaded SUMO network {uploaded.file_name} is not on the server;"
            " load it again in SUMO settings",
            code=NETWORK_NOT_FOUND,
        )
    raise GenerationError(
        f"SUMO network {net_file} is unavailable; load it in SUMO settings",
        code=NETWORK_MISSING,
    )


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
    routes = {}
    if document.cars:
        built = build_sumo_routes(network, document.cars, _map_offsets(document))
        routes = dict(enumerate(built))
    return render_routes(document.settings, document.cars, routes)


def _polygons(document: ScenarioDocument, network: SumoNetwork) -> str:
    offsets = Point(0.0, 0.0)
    if document.buildings:
        offsets = coordinate_offsets(network, _map_offsets(document))
    return render_polygons(document.buildings, offsets)

"""Artery omnetpp.ini, ported from the editor's exporters/ui/artery.ts.

The output matches the editor's byte for byte on valid input, except that
quoted strings are escaped (the editor put them between quotes as is).
"""

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import js_fixed, js_value, omnet_string
from app.scenario_format.entities import Pedestrian, Rsu
from app.scenario_format.settings.simulators import ArterySettings

FILE_NAME = "artery.ini"


def _service(service_type: str, port: int) -> str:
    """A service element; its quotes are escaped because it sits in an ini string."""
    return rf"<service type=\"{service_type}\"><listener port=\"{port}\"/></service>"


CA_SERVICE = _service("artery.application.CaService", 2001)
DENM_SERVICE = _service("artery.application.DenmService", 2002)
CP_SERVICE = _service("artery.cp.CpService", 2003)


class ArteryGenerator(ConfigGenerator):
    key = "artery"
    title = "Artery"
    files = (ConfigFileSpec("config", "OMNeT++ config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        return [GeneratedFile("config", FILE_NAME, render_artery_ini(document))]


def render_artery_ini(document: ScenarioDocument) -> str:
    settings = document.settings
    artery = settings.artery
    omnet = settings.omnet
    vehicle_services = _services(
        CA_SERVICE,
        DENM_SERVICE if artery.denm_enabled else "",
        CP_SERVICE if artery.cp_service_enabled else "",
    )
    rsus = "\n".join(
        _rsu(index, rsu, artery, omnet.bitrate)
        for index, rsu in enumerate(document.rsus)
    )
    pedestrians = "\n".join(
        _pedestrian(index, pedestrian)
        for index, pedestrian in enumerate(document.pedestrians)
    )
    return f"""[General]
network = artery.inet.PoweredInetRadioMedium
sim-time-limit = {js_value(settings.sim_duration)}s
debug-on-errors = true

*.traci.core.version = -1
*.traci.launcher.typename = "PosixLauncher"
*.traci.launcher.sumocfg = {omnet_string(artery.sumo_config)}
*.traci.launcher.stepLength = {js_value(artery.sumo_step_length)}s
*.traci.launcher.seed = {js_value(artery.sumo_seed)}

*.node[*].middleware.updateInterval = {js_value(artery.middleware_update_interval)}ms
*.node[*].middleware.datetime = {omnet_string(artery.datetime)}
*.node[*].middleware.services = {vehicle_services}
*.node[*].wlan[0].radio.transmitter.power = {js_value(omnet.tx_power)}dBm
*.node[*].wlan[0].mac.bitrate = {js_value(omnet.bitrate)}Mbps
*.node[*].vanetza[0].cam.minInterval = {js_value(artery.cam_interval_min)}ms
*.node[*].vanetza[0].cam.maxInterval = {js_value(artery.cam_interval_max)}ms

**.numRSU = {len(document.rsus)}
{rsus}

**.numPedestrian = {len(document.pedestrians)}
{pedestrians}
"""


def _services(*services: str) -> str:
    return f'xml("<services>{"".join(services)}</services>")'


def _rsu(index: int, rsu: Rsu, artery: ArterySettings, bitrate: float) -> str:
    node = f"*.rsu[{index}]"
    services = _services(
        CA_SERVICE if artery.rsu_cam_enabled else "",
        DENM_SERVICE if artery.rsu_denm_enabled else "",
    )
    return f"""
{node}.mobility.x = {js_fixed(rsu.x, 1)}
{node}.mobility.y = {js_fixed(rsu.y, 1)}
{node}.mobility.z = {js_fixed(rsu.z, 1)}
{node}.middleware.updateInterval = {js_value(artery.middleware_update_interval)}ms
{node}.middleware.datetime = {omnet_string(artery.datetime)}
{node}.middleware.services = {services}
{node}.wlan[0].radio.transmitter.power = {js_value(rsu.tx_power)}dBm
{node}.wlan[0].radio.centerFrequency = {js_value(rsu.frequency)}Hz
{node}.wlan[0].mac.bitrate = {js_value(bitrate)}Mbps
{node}.appl.communicationRange = {js_value(rsu.range)}m
{node}.vanetza[0].access.protocol = {omnet_string(rsu.protocol)}
{node}.vanetza[0].network.protocol = {omnet_string(rsu.network_protocol)}
{node}.antenna.type = {omnet_string(rsu.antenna_type)}
{node}.antenna.height = {js_value(rsu.antenna_height)}m
{node}.antenna.gain = {js_value(rsu.antenna_gain)}dBi
{node}.antenna.azimuth = {js_value(rsu.azimuth)}
{node}.antenna.tilt = {js_value(rsu.tilt)}
{node}.appl.camInterval = {js_value(rsu.cam_interval)}ms"""


def _pedestrian(index: int, pedestrian: Pedestrian) -> str:
    node = f"*.pedestrian[{index}]"
    return f"""
{node}.mobility.x = {js_fixed(pedestrian.x, 1)}
{node}.mobility.y = {js_fixed(pedestrian.y, 1)}
{node}.mobility.z = {js_fixed(pedestrian.z, 1)}
{node}.wlan[0].radio.transmitter.power = {js_value(pedestrian.tx_power)}dBm
{node}.wlan[0].radio.centerFrequency = {js_value(pedestrian.frequency)}Hz
{node}.vanetza[0].access.protocol = {omnet_string(pedestrian.protocol)}
{node}.appl.beaconInterval = {js_value(pedestrian.beacon_interval)}ms"""

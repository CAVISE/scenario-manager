from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import omnet_string
from app.scenario_format.entities import Pedestrian, Rsu
from app.scenario_format.settings.simulators import ArterySettings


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
        return [GeneratedFile("config", "artery.ini", _render_ini(document))]


def _render_ini(document: ScenarioDocument) -> str:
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
sim-time-limit = {settings.sim_duration}s
debug-on-errors = true

*.traci.core.version = -1
*.traci.launcher.typename = "PosixLauncher"
*.traci.launcher.sumocfg = {omnet_string(artery.sumo_config)}
*.traci.launcher.stepLength = {artery.sumo_step_length}s
*.traci.launcher.seed = {artery.sumo_seed}

*.node[*].middleware.updateInterval = {artery.middleware_update_interval}ms
*.node[*].middleware.datetime = {omnet_string(artery.datetime)}
*.node[*].middleware.services = {vehicle_services}
*.node[*].wlan[0].radio.transmitter.power = {omnet.tx_power}dBm
*.node[*].wlan[0].mac.bitrate = {omnet.bitrate}Mbps
*.node[*].vanetza[0].cam.minInterval = {artery.cam_interval_min}ms
*.node[*].vanetza[0].cam.maxInterval = {artery.cam_interval_max}ms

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
{node}.mobility.x = {rsu.x:.1f}
{node}.mobility.y = {rsu.y:.1f}
{node}.mobility.z = {rsu.z:.1f}
{node}.middleware.updateInterval = {artery.middleware_update_interval}ms
{node}.middleware.datetime = {omnet_string(artery.datetime)}
{node}.middleware.services = {services}
{node}.wlan[0].radio.transmitter.power = {rsu.tx_power}dBm
{node}.wlan[0].radio.centerFrequency = {rsu.frequency}Hz
{node}.wlan[0].mac.bitrate = {bitrate}Mbps
{node}.appl.communicationRange = {rsu.range}m
{node}.vanetza[0].access.protocol = {omnet_string(rsu.protocol)}
{node}.vanetza[0].network.protocol = {omnet_string(rsu.network_protocol)}
{node}.antenna.type = {omnet_string(rsu.antenna_type)}
{node}.antenna.height = {rsu.antenna_height}m
{node}.antenna.gain = {rsu.antenna_gain}dBi
{node}.antenna.azimuth = {rsu.azimuth}
{node}.antenna.tilt = {rsu.tilt}
{node}.appl.camInterval = {rsu.cam_interval}ms"""


def _pedestrian(index: int, pedestrian: Pedestrian) -> str:
    node = f"*.pedestrian[{index}]"
    return f"""
{node}.mobility.x = {pedestrian.x:.1f}
{node}.mobility.y = {pedestrian.y:.1f}
{node}.mobility.z = {pedestrian.z:.1f}
{node}.wlan[0].radio.transmitter.power = {pedestrian.tx_power}dBm
{node}.wlan[0].radio.centerFrequency = {pedestrian.frequency}Hz
{node}.vanetza[0].access.protocol = {omnet_string(pedestrian.protocol)}
{node}.appl.beaconInterval = {pedestrian.beacon_interval}ms"""

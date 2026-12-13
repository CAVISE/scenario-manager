from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.scenario_format.entities import Pedestrian, Rsu


class VeinsGenerator(ConfigGenerator):
    key = "veins"
    title = "Veins (OMNeT++)"
    files = (ConfigFileSpec("config", "OMNeT++ config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        return [GeneratedFile("config", "omnetpp.ini", _render_ini(document))]


def _render_ini(document: ScenarioDocument) -> str:
    settings = document.settings
    omnet = settings.omnet
    rsus = "\n".join(_rsu(index, rsu) for index, rsu in enumerate(document.rsus))
    pedestrians = "\n".join(
        _pedestrian(index, pedestrian)
        for index, pedestrian in enumerate(document.pedestrians)
    )
    service_channel = "false" if omnet.protocol == "ITS-G5" else "true"
    return f"""[General]
network = V2XScenario
sim-time-limit = {settings.sim_duration}s
debug-on-errors = true

*.playgroundSizeX = 5000m
*.playgroundSizeY = 5000m
*.playgroundSizeZ = 50m

*.connectionManager.sendDirect = true
*.connectionManager.maxInterfDist = {omnet.max_interf_dist}m
*.connectionManager.drawMaxInterfDist = false

*.node[*].nic.mac1609_4.txPower = {omnet.tx_power}dBm
*.node[*].nic.mac1609_4.bitrate = {omnet.bitrate}Mbps
*.node[*].nic.phy80211p.sensitivity = -89dBm
*.node[*].nic.phy80211p.useThermalNoise = true
*.node[*].nic.phy80211p.thermalNoise = -110dBm
*.node[*].nic.phy80211p.decider = xmldoc("config.xml")
*.node[*].nic.phy80211p.analogueModels = xmldoc("config.xml")

*.node[*].appl.headerLength = 80 bit
*.node[*].appl.beaconInterval = {omnet.beaconing_interval}ms
*.node[*].appl.dataOnSch = false
*.node[*].nic.mac1609_4.useServiceChannel = {service_channel}

**.numVehicles = {len(document.cars)}
**.numRSU = {len(document.rsus)}
{rsus}

**.numPedestrian = {len(document.pedestrians)}
{pedestrians}
"""


def _rsu(index: int, rsu: Rsu) -> str:
    node = f"*.rsu[{index}]"
    return f"""
{node}.mobility.x = {rsu.x:.1f}
{node}.mobility.y = {rsu.y:.1f}
{node}.mobility.z = {rsu.z:.1f}
{node}.appl.txPower = {rsu.tx_power}dBm
{node}.appl.communicationRange = {rsu.range}m"""


def _pedestrian(index: int, pedestrian: Pedestrian) -> str:
    node = f"*.pedestrian[{index}]"
    return f"""
{node}.mobility.x = {pedestrian.x:.1f}
{node}.mobility.y = {pedestrian.y:.1f}
{node}.mobility.z = {pedestrian.z:.1f}
{node}.appl.txPower = {pedestrian.tx_power}dBm
{node}.appl.beaconInterval = {pedestrian.beacon_interval}ms"""

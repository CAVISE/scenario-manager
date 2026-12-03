"""Veins omnetpp.ini, ported from the editor's exporters/ui/omnet.ts.

The output matches the editor's byte for byte. The file holds only numbers,
so nothing needs escaping. DSRC is already ITS-G5 in the settings, as in the
editor's export.
"""

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import js_fixed, js_value
from app.scenario_format.entities import Pedestrian, Rsu

FILE_NAME = "omnetpp.ini"


class VeinsGenerator(ConfigGenerator):
    key = "veins"
    title = "Veins (OMNeT++)"
    files = (ConfigFileSpec("config", "OMNeT++ config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        return [GeneratedFile("config", FILE_NAME, render_veins_ini(document))]


def render_veins_ini(document: ScenarioDocument) -> str:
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
sim-time-limit = {js_value(settings.sim_duration)}s
debug-on-errors = true

*.playgroundSizeX = 5000m
*.playgroundSizeY = 5000m
*.playgroundSizeZ = 50m

*.connectionManager.sendDirect = true
*.connectionManager.maxInterfDist = {js_value(omnet.max_interf_dist)}m
*.connectionManager.drawMaxInterfDist = false

*.node[*].nic.mac1609_4.txPower = {js_value(omnet.tx_power)}dBm
*.node[*].nic.mac1609_4.bitrate = {js_value(omnet.bitrate)}Mbps
*.node[*].nic.phy80211p.sensitivity = -89dBm
*.node[*].nic.phy80211p.useThermalNoise = true
*.node[*].nic.phy80211p.thermalNoise = -110dBm
*.node[*].nic.phy80211p.decider = xmldoc("config.xml")
*.node[*].nic.phy80211p.analogueModels = xmldoc("config.xml")

*.node[*].appl.headerLength = 80 bit
*.node[*].appl.beaconInterval = {js_value(omnet.beaconing_interval)}ms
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
{node}.mobility.x = {js_fixed(rsu.x, 1)}
{node}.mobility.y = {js_fixed(rsu.y, 1)}
{node}.mobility.z = {js_fixed(rsu.z, 1)}
{node}.appl.txPower = {js_value(rsu.tx_power)}dBm
{node}.appl.communicationRange = {js_value(rsu.range)}m"""


def _pedestrian(index: int, pedestrian: Pedestrian) -> str:
    node = f"*.pedestrian[{index}]"
    return f"""
{node}.mobility.x = {js_fixed(pedestrian.x, 1)}
{node}.mobility.y = {js_fixed(pedestrian.y, 1)}
{node}.mobility.z = {js_fixed(pedestrian.z, 1)}
{node}.appl.txPower = {js_value(pedestrian.tx_power)}dBm
{node}.appl.beaconInterval = {js_value(pedestrian.beacon_interval)}ms"""

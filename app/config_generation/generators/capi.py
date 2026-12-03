"""CAPI omnet.ini, services.xml and sensors.xml, ported from the editor's
exporters/ui/capi.ts.

The output matches the editor's byte for byte on valid input, except that
quoted ini strings and XML attribute values are escaped (the editor inserted
them as is). Unquoted values such as `5.9 GHz` are OMNeT++ expressions and
stay as written.
"""

from xml.sax.saxutils import escape

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import js_value, omnet_string
from app.scenario_format.settings.simulators import CapiExtraConfig, CapiSettings

SENSORS_XML = '<?xml version="1.0" encoding="UTF-8"?>\n<sensors>\n</sensors>'


class CapiGenerator(ConfigGenerator):
    key = "capi"
    title = "CAPI"
    files = (
        ConfigFileSpec("omnet", "OMNeT++ config"),
        ConfigFileSpec("services", "Services"),
        ConfigFileSpec("sensors", "Sensors"),
    )

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        capi = document.settings.capi
        return [
            GeneratedFile("omnet", "omnet.ini", render_capi_ini(capi)),
            GeneratedFile(
                "services",
                "services.xml",
                render_services_xml(capi),
                "application/xml",
            ),
            GeneratedFile("sensors", "sensors.xml", SENSORS_XML, "application/xml"),
        ]


def render_capi_ini(capi: CapiSettings) -> str:
    extra_configs = "\n".join(_extra_config(config) for config in capi.extra_configs)
    return f"""[General]
network = {capi.network}
cmdenv-express-mode = {js_value(capi.cmdenv_express_mode)}
cmdenv-output-file = {omnet_string(capi.cmdenv_output_file)}
*.withCAPI = true
*.capi.cmdenv-log-level = {capi.capi_log_level}
**.cmdenv-log-level = warn
**.scalar-recording = {js_value(capi.scalar_recording)}
**.vector-recording = {js_value(capi.vector_recording)}

*.traci.core.version = -1
*.traci.launcher.typename = "ConnectLauncher"
*.traci.launcher.hostname = {omnet_string(capi.traci_hostname)}
*.traci.launcher.port = {js_value(capi.traci_port)}
*.traci.launcher.clientId = {js_value(capi.client_id)}

*.capi.address = {omnet_string(capi.address)}

*.node[*].wlan[*].typename = "VanetNic"
*.node[*].wlan[*].radio.channelNumber = {js_value(capi.channel_number)}
*.node[*].wlan[*].radio.carrierFrequency = {capi.carrier_frequency}
*.node[*].wlan[*].radio.transmitter.power = {capi.tx_power}

*.node[*].middleware.updateInterval = {js_value(capi.middleware_update_interval)}s
*.node[*].middleware.datetime = {omnet_string(capi.datetime)}
*.node[*].middleware.services = xmldoc("services.xml")
{extra_configs}"""


def _extra_config(config: CapiExtraConfig) -> str:
    return f"""
[Config {config.name}]
*.radioMedium.pathLossType = {omnet_string(config.path_loss_type)}
*.radioMedium.pathLoss.withSmallScaleVariations = {js_value(config.small_scale_variations)}
*.radioMedium.pathLoss.withVisualization = {js_value(config.visualization)}"""


def render_services_xml(capi: CapiSettings) -> str:
    services: list[str] = []
    if capi.ca_service_enabled:
        services.append(f"""\t<service type="artery.application.CaService">
\t\t<listener port="{js_value(capi.ca_service_port)}"/>
\t</service>""")
    if capi.cosim_service_enabled:
        pattern = escape(capi.cosim_filter_pattern, {'"': "&quot;"})
        services.append(f"""\t<service type="cavise.application.CosimService">
\t\t<listener port="{js_value(capi.cosim_service_port)}"/>
\t\t<filters>
\t\t    <name pattern="{pattern}"/>
\t\t</filters>
\t</service>""")
    body = "\n".join(services)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<services>
{body}
</services>"""

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import to_yaml

CONSTANTS = {"kph_to_mps": 3.6, "deg_to_rad": 0.0174533}


class MpcGenerator(ConfigGenerator):
    key = "mpc"
    title = "MPC"
    files = (ConfigFileSpec("config", "Controller config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        yaml_text = to_yaml({**document.settings.mpc.model_dump(), **CONSTANTS})
        return [
            GeneratedFile("config", "mpc_config.yaml", yaml_text, "application/yaml")
        ]

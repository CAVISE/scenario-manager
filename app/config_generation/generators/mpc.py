"""MPC controller YAML, ported from the editor's exporters/ui/mpc.ts.

The output matches the editor's byte for byte, except that numbers in
exponent form get the dot YAML needs (`1.0e-7`, not `1e-7`).
"""

from collections.abc import Iterable

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import yaml_number
from app.scenario_format.settings.simulators import MpcSettings

FILE_NAME = "mpc_config.yaml"


class MpcGenerator(ConfigGenerator):
    key = "mpc"
    title = "MPC"
    files = (ConfigFileSpec("config", "Controller config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        yaml_text = render_mpc_yaml(document.settings.mpc)
        return [GeneratedFile("config", FILE_NAME, yaml_text, "application/yaml")]


def render_mpc_yaml(m: MpcSettings) -> str:
    n = yaml_number
    return f"""# system
NX: {n(m.NX)}
NU: {n(m.NU)}
T: {n(m.T)}
T_aug: {n(m.T_aug)}
dist_stop: {n(m.dist_stop)}
speed_stop: {n(m.speed_stop)}
time_max: {n(m.time_max)}
iter_max: {n(m.iter_max)}
target_speed: {n(m.target_speed)}
n_ind: {n(m.n_ind)}
dt: {n(m.dt)}
d_dist: {n(m.d_dist)}
du_res: {n(m.du_res)}
# mpc
Qf: {_vector(m.Qf)}
R: {_vector(m.R)}
Rd: {_vector(m.Rd)}
# vehicle
RF: {n(m.RF)}
RB: {n(m.RB)}
W: {n(m.W)}
wd_ratio: {n(m.wd_ratio)}
WB: {n(m.WB)}
TR: {n(m.TR)}
TW: {n(m.TW)}
steer_deg: {n(m.steer_deg)}
steer_change_deg: {n(m.steer_change_deg)}
speed_max_kph: {n(m.speed_max_kph)}
speed_min_kph: {n(m.speed_min_kph)}
acceleration_max: {n(m.acceleration_max)}
# consts
kph_to_mps: 3.6
deg_to_rad: 0.0174533"""


def _vector(values: Iterable[float]) -> str:
    return f"[{', '.join(yaml_number(value) for value in values)}]"

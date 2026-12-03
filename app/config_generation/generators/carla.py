"""CARLA scenario YAML, ported from the editor's exporters/ui/carla.ts.

The output matches the editor's byte for byte on valid input. Differences:
the RSU name is escaped as a JSON string (the editor put it between quotes
as is), a car model that is not a plain YAML scalar is quoted, and numbers in
exponent form get the dot YAML needs. Enum values and the map name come from
closed lists, so they are printed bare like the editor does.
"""

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import Lines, js_fixed, json_string, yaml_scalar
from app.scenario_format.entities import Car, Position, Rsu
from app.scenario_format.settings.carla import CarlaSettings

FILE_NAME = "carla_config.yaml"
DEFAULT_MODEL = "vehicle.tesla.model3"
DEGREES_PER_RADIAN = 57.2958  # the editor's rounded factor; yaw must match it


class CarlaGenerator(ConfigGenerator):
    key = "carla"
    title = "CARLA"
    files = (ConfigFileSpec("config", "Scenario config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        yaml_text = render_carla_yaml(document)
        return [GeneratedFile("config", FILE_NAME, yaml_text, "application/yaml")]


def render_carla_yaml(document: ScenarioDocument) -> str:
    settings = document.settings
    carla = settings.carla
    lines: Lines = [
        "world:",
        f"  town: {document.map}",
        f"  weather: {carla.weather_preset}",
        f"  sync_mode: {yaml_scalar(carla.synchronous_mode)}",
        f"  fixed_delta_seconds: {yaml_scalar(carla.fixed_delta_seconds)}",
        f"  client_port: {yaml_scalar(carla.client_port)}",
        f"  seed: {yaml_scalar(carla.seed)}",
        f"  simulation_time: {yaml_scalar(settings.sim_duration)}",
        "",
        "traffic_manager:",
        f"  port: {yaml_scalar(carla.traffic_manager_port)}",
        f"  num_vehicles: {yaml_scalar(carla.num_vehicles)}",
        f"  num_pedestrians: {yaml_scalar(carla.num_pedestrians)}",
        "",
        "scenario:",
    ]
    if document.cars:
        lines.append("  single_cav_list:")
        for index, car in enumerate(document.cars):
            _car(lines, index, car, settings.omnet.max_interf_dist)
    if document.rsus:
        lines.append("  rsu_list:")
        for index, rsu in enumerate(document.rsus):
            _rsu(lines, index, rsu)
    _sensors(lines, carla)
    return "\n".join(lines)


def _xyz(position: Position) -> str:
    return ", ".join(
        js_fixed(value, 2) for value in (position.x, position.y, position.z)
    )


def _car(lines: Lines, index: int, car: Car, communication_range: float) -> None:
    yaw = js_fixed(car.rotation * DEGREES_PER_RADIAN, 1) if car.rotation else "0.0"
    color = car.color.rjust(6, "0")
    lines += [
        f"    - id: {index}",
        f"      model: {yaml_scalar(car.model or DEFAULT_MODEL)}",
        f'      color: "0x{color}"',
        "      spawn_position:",
        f"        - [{_xyz(car)}, 0.0, {yaw}, 0.0]",
    ]
    if car.points:
        lines.append("      destination:")
        lines += [f"        - [{_xyz(point)}]" for point in car.points]
    lines += [
        "      v2x:",
        f"        communication_range: {yaml_scalar(communication_range)}",
        "",
    ]


def _rsu(lines: Lines, index: int, rsu: Rsu) -> None:
    lines.append(f"    - id: {index}")
    if rsu.name:
        lines.append(f"      name: {json_string(rsu.name)}")
    lines += [
        "      spawn_position:",
        f"        - [{_xyz(rsu)}, 0.0, {js_fixed(rsu.azimuth, 1)}, 0.0]",
        "      v2x:",
        f"        communication_range: {yaml_scalar(rsu.range)}",
        f"        tx_power: {yaml_scalar(rsu.tx_power)}",
        f"        frequency: {yaml_scalar(rsu.frequency)}",
        f"        protocol: {rsu.protocol}",
        f"        network_protocol: {rsu.network_protocol}",
        f"        cam_interval: {yaml_scalar(rsu.cam_interval)}",
        "      antenna:",
        f"        type: {rsu.antenna_type}",
        f"        height: {yaml_scalar(rsu.antenna_height)}",
        f"        gain: {yaml_scalar(rsu.antenna_gain)}",
        f"        polarization: {rsu.polarization}",
        "",
    ]


def _sensors(lines: Lines, carla: CarlaSettings) -> None:
    sensors = carla.sensors
    lines.append("sensor:")
    if sensors.camera:
        lines += [
            "  camera:",
            "    - name: front_camera",
            f"      fov: {yaml_scalar(carla.camera_fov)}",
            "      image_size_x: 1280",
            "      image_size_y: 720",
            "      spawn_point: [1.5, 0.0, 2.4, 0.0, 0.0, 0.0]",
            "",
        ]
    if sensors.lidar:
        lines += [
            "  lidar:",
            "    - name: lidar",
            f"      channels: {yaml_scalar(carla.lidar_channels)}",
            f"      range: {yaml_scalar(carla.lidar_range)}",
            "      points_per_second: 100000",
            "      rotation_frequency: 20",
            "      spawn_point: [0.0, 0.0, 2.5, 0.0, 0.0, 0.0]",
            "",
        ]
    if sensors.radar:
        lines += [
            "  radar:",
            "    - name: radar",
            "      horizontal_fov: 30",
            "      vertical_fov: 10",
            "      range: 100",
            "      spawn_point: [2.0, 0.0, 1.0, 0.0, 0.0, 0.0]",
            "",
        ]
    if sensors.gnss:
        lines += [
            "  gnss:",
            "    - name: gnss",
            "      spawn_point: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]",
            "",
        ]
    if sensors.imu:
        lines += [
            "  imu:",
            "    - name: imu",
            "      spawn_point: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]",
            "",
        ]

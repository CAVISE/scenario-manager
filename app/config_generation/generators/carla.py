import math
from typing import Any

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import position_xyz, to_yaml
from app.scenario_format.entities import Car, Rsu
from app.scenario_format.settings.carla import CarlaSettings

DEFAULT_MODEL = "vehicle.tesla.model3"


class CarlaGenerator(ConfigGenerator):
    key = "carla"
    title = "CARLA"
    files = (ConfigFileSpec("config", "Scenario config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        yaml_text = to_yaml(_config(document))
        return [
            GeneratedFile("config", "carla_config.yaml", yaml_text, "application/yaml")
        ]


def _config(document: ScenarioDocument) -> dict[str, Any]:
    settings = document.settings
    carla = settings.carla
    scenario: dict[str, Any] = {}
    if document.cars:
        communication_range = settings.omnet.max_interf_dist
        scenario["single_cav_list"] = [
            _car(index, car, communication_range)
            for index, car in enumerate(document.cars)
        ]
    if document.rsus:
        scenario["rsu_list"] = [
            _rsu(index, rsu) for index, rsu in enumerate(document.rsus)
        ]
    return {
        "world": {
            "town": document.map,
            "weather": carla.weather_preset,
            "sync_mode": carla.synchronous_mode,
            "fixed_delta_seconds": carla.fixed_delta_seconds,
            "client_port": carla.client_port,
            "seed": carla.seed,
            "simulation_time": settings.sim_duration,
        },
        "traffic_manager": {
            "port": carla.traffic_manager_port,
            "num_vehicles": carla.num_vehicles,
            "num_pedestrians": carla.num_pedestrians,
        },
        "scenario": scenario,
        "sensor": _sensors(carla),
    }


def _car(index: int, car: Car, communication_range: float) -> dict[str, Any]:
    yaw = round(math.degrees(car.rotation or 0), 1)
    entry: dict[str, Any] = {
        "id": index,
        "model": car.model or DEFAULT_MODEL,
        "color": f"0x{car.color.rjust(6, '0')}",
        "spawn_position": [[*position_xyz(car), 0.0, yaw, 0.0]],
    }
    if car.points:
        entry["destination"] = [position_xyz(point) for point in car.points]
    entry["v2x"] = {"communication_range": communication_range}
    return entry


def _rsu(index: int, rsu: Rsu) -> dict[str, Any]:
    entry: dict[str, Any] = {"id": index}
    if rsu.name:
        entry["name"] = rsu.name
    entry["spawn_position"] = [[*position_xyz(rsu), 0.0, round(rsu.azimuth, 1), 0.0]]
    entry["v2x"] = {
        "communication_range": rsu.range,
        "tx_power": rsu.tx_power,
        "frequency": rsu.frequency,
        "protocol": rsu.protocol,
        "network_protocol": rsu.network_protocol,
        "cam_interval": rsu.cam_interval,
    }
    entry["antenna"] = {
        "type": rsu.antenna_type,
        "height": rsu.antenna_height,
        "gain": rsu.antenna_gain,
        "polarization": rsu.polarization,
    }
    return entry


def _sensors(carla: CarlaSettings) -> dict[str, Any]:
    sensors = carla.sensors
    result: dict[str, Any] = {}
    if sensors.camera:
        result["camera"] = [
            {
                "name": "front_camera",
                "fov": carla.camera_fov,
                "image_size_x": 1280,
                "image_size_y": 720,
                "spawn_point": [1.5, 0.0, 2.4, 0.0, 0.0, 0.0],
            }
        ]
    if sensors.lidar:
        result["lidar"] = [
            {
                "name": "lidar",
                "channels": carla.lidar_channels,
                "range": carla.lidar_range,
                "points_per_second": 100000,
                "rotation_frequency": 20,
                "spawn_point": [0.0, 0.0, 2.5, 0.0, 0.0, 0.0],
            }
        ]
    if sensors.radar:
        result["radar"] = [
            {
                "name": "radar",
                "horizontal_fov": 30,
                "vertical_fov": 10,
                "range": 100,
                "spawn_point": [2.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            }
        ]
    if sensors.gnss:
        result["gnss"] = [{"name": "gnss", "spawn_point": [0.0] * 6}]
    if sensors.imu:
        result["imu"] = [{"name": "imu", "spawn_point": [0.0] * 6}]
    return result

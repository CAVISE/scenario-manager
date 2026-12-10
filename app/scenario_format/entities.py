"""Scene objects in the shape the editor keeps them in.

Coordinates are editor coordinates (OpenDRIVE re-centred by libOpenDRIVE);
angles are radians. Defaults match the frontend's create/restore defaults, so
an old scenario that lacks a field gets what the editor would show.
"""

from typing import Annotated, Literal

from pydantic import Field

from app.scenario_format.base import Rgb, SafeInt, SingleLine, StrictModel, V2xProtocol

CameraPosition = tuple[float, float, float, float]


class Position(StrictModel):
    x: float
    y: float
    z: float


class Lidar(Position):
    rotation: float = 0
    range: float = 50
    channels: SafeInt = 32
    rotation_frequency: float = 10


class SumoStop(StrictModel):
    lane: SingleLine
    startPos: float
    endPos: float
    duration: float


class CarSensing(StrictModel):
    perception_activate: bool | None = None
    camera_visualize: SafeInt | None = None
    camera_num: SafeInt | None = None
    lidar_visualize: bool | None = None
    lidar_channels: SafeInt | None = None
    lidar_range: float | None = None


class CarV2x(StrictModel):
    enabled: bool | None = None
    communication_range: float | None = None


class SelfInformerService(StrictModel):
    type: Literal["self_informer"]


class AimClientService(StrictModel):
    type: Literal["aim_client"]
    debug: bool | None = None


class MovementControllerService(StrictModel):
    type: Literal["movement_controller"]


CarService = Annotated[
    SelfInformerService | AimClientService | MovementControllerService,
    Field(discriminator="type"),
]


class Car(Position):
    id: SingleLine | None = None
    color: str = Field(default="00ff00", pattern=r"^[0-9a-fA-F]{1,6}$")
    model: SingleLine = "car"
    visual_model: Literal["legacy", "car2"] = "legacy"
    scale: float = 1
    rotation: float = 0
    speed: float = 60
    points: list[Position] = Field(default_factory=list)
    lidars: list[Lidar] = Field(default_factory=list)
    opencda_id: SafeInt | None = None
    opencda_carla_model: SingleLine | None = None
    opencda_name: SingleLine | None = None
    opencda_max_speed: float | None = None
    opencda_ignore_traffic_light: bool | None = None
    opencda_overtake_allowed: bool | None = None
    opencda_collision_time_ahead: float | None = None
    opencda_local_planner_debug: bool | None = None
    opencda_local_planner_debug_trajectory: bool | None = None
    opencda_spawn_special: float | None = None
    opencda_sensing: CarSensing | None = None
    opencda_color: Rgb | None = None
    opencda_v2x: CarV2x | None = None
    opencda_behavior_services: list[CarService] | None = None
    sumo_depart: float | None = None
    sumo_depart_lane: SingleLine | None = None
    sumo_depart_pos: float | None = None
    sumo_max_speed: float | None = None
    sumo_edges: SingleLine | None = None
    sumo_vtype: SingleLine | None = None
    sumo_stop: SumoStop | None = None


class AimServerService(StrictModel):
    type: Literal["aim_server"]
    debug: bool | None = None
    control_radius: float | None = None
    control_center_location: Position | None = None
    model: SingleLine | None = None
    underling_model: SingleLine | None = None
    hidden_channels: SafeInt | None = None
    weight: SingleLine | None = None
    priority: float | None = None


class RsuSensing(StrictModel):
    perception_activate: bool | None = None
    detection_range: float | None = None
    camera_visualize: SafeInt | None = None
    camera_num: SafeInt | None = None
    camera_positions: list[CameraPosition] | None = None
    lidar_visualize: bool | None = None
    lidar_channels: SafeInt | None = None
    lidar_range: float | None = None
    lidar_points_per_second: SafeInt | None = None
    lidar_rotation_frequency: float | None = None
    lidar_upper_fov: float | None = None
    lidar_lower_fov: float | None = None
    lidar_dropoff_general_rate: float | None = None
    lidar_dropoff_intensity_limit: float | None = None
    lidar_dropoff_zero_intensity: float | None = None
    lidar_noise_stddev: float | None = None
    localization_activate: bool | None = None
    gnss_noise_alt_stddev: float | None = None
    gnss_noise_lat_stddev: float | None = None
    gnss_noise_lon_stddev: float | None = None


class Rsu(Position):
    id: SingleLine | None = None
    name: SingleLine = ""
    model: Literal["hydrant", "traffic-light"] = "hydrant"
    tx_power: float = 23
    frequency: float = 5.9e9
    range: float = 500
    protocol: V2xProtocol = "ITS-G5"
    network_protocol: Literal["GeoNetworking", "BTP", "IPv4", "IPv6"] = "GeoNetworking"
    antenna_type: Literal["isotropic", "dipole", "tr38901", "planar_array"] = (
        "isotropic"
    )
    antenna_height: float = 5
    antenna_gain: float = 0
    polarization: Literal["vertical", "horizontal", "cross"] = "vertical"
    mimo_rows: SafeInt = 1
    mimo_columns: SafeInt = 1
    element_spacing: float = 0.5
    azimuth: float = 0
    tilt: float = 0
    cam_interval: float = 100
    beacon_interval: float = 1000
    scenario: str = ""  # an RSU script; never written to a config
    opencda_name: SingleLine | None = None
    opencda_id: SafeInt | None = None
    opencda_color: Rgb | None = None
    opencda_behavior_services: list[AimServerService] | None = None
    opencda_sensing: RsuSensing | None = None


class Pedestrian(Position):
    id: SingleLine | None = None
    speed: float = 1.2
    cross_factor: float = 0.5
    is_invincible: bool = False
    tx_power: float = 10
    frequency: float = 5.9e9
    protocol: Literal["DSRC", "C-V2X"] = "DSRC"
    beacon_interval: float = 1000


class Building(Position):
    id: SingleLine | None = None
    name: SingleLine = ""
    width: float = 20
    depth: float = 20
    height: float = 20
    scale: float = 1
    rotation: float = 0
    material: Literal["concrete", "glass", "wood", "brick", "metal"] = "concrete"

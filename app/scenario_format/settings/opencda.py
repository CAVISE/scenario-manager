from typing import Any, ClassVar, Literal

from pydantic import Field, model_validator

from app.scenario_format.base import Port, Rgb, SafeInt, SingleLine, StrictModel

PositionSource = Literal["estimated", "ground_truth"]


class BlueprintClassWeights(StrictModel):
    car: float = 0.5
    truck: float = 0.1
    bus: float = 0.1
    bicycle: float = 0.1
    motorcycle: float = 0.1


class LidarSim(StrictModel):
    dropoff_general_rate: float = 0
    dropoff_intensity_limit: float = 1
    dropoff_zero_intensity: float = 0
    noise_stddev: float = 0


class LocalPlanner(StrictModel):
    buffer_size: SafeInt = 12
    trajectory_update_freq: SafeInt = 15
    waypoint_update_freq: SafeInt = 9
    min_dist: float = 3
    trajectory_dt: float = 0.2
    debug: bool = True
    debug_trajectory: bool = True


class GnssNoise(StrictModel):
    alt_stddev: float = 0.001
    lat_stddev: float = 1e-6
    lon_stddev: float = 1e-6
    heading_direction_stddev: float = 0.1
    speed_stddev: float = 0.2


class MapManager(StrictModel):
    pixels_per_meter: float = 2
    raster_size: tuple[SafeInt, SafeInt] = (224, 224)
    lane_sample_resolution: float = 0.1
    visualize: bool = False
    activate: bool = True


class SafetyManager(StrictModel):
    print_message: bool = True
    collision_history_size: SafeInt = 30
    collision_col_thresh: float = 1
    stuck_len_thresh: SafeInt = 500
    stuck_speed_thresh: float = 0.5
    traffic_light_dist_thresh: float = 20


class ControllerPid(StrictModel):
    type: SingleLine = "pid_controller"
    lat_k_p: float = 0.75
    lat_k_d: float = 0.02
    lat_k_i: float = 0.4
    lon_k_p: float = 0.37
    lon_k_d: float = 0.024
    lon_k_i: float = 0.032
    dynamic: bool = False
    max_brake: float = 1
    max_throttle: float = 1
    max_steering: float = 0.45


class PlatoonBase(StrictModel):
    max_capacity: SafeInt = 10
    inter_gap: float = 0.6
    open_gap: float = 1.2
    warm_up_speed: float = 55
    change_leader_speed: bool = True
    leader_speeds_profile: tuple[float, float] = (85, 95)
    stage_duration: float = 10
    metric_time_gap_warmup: SafeInt = 100
    metric_distance_gap_warmup: SafeInt = 100


class Metrics(StrictModel):
    localization_trace_warmup: SafeInt = 0
    behavior_speed_warmup: SafeInt = 1
    behavior_acceleration_warmup: SafeInt = 1
    behavior_ttc_warmup: SafeInt = 1
    behavior_hard_brake_warmup: SafeInt = 1


class VehicleBehaviorServices(StrictModel):
    self_informer: bool = True
    movement_controller: bool = True


class CoopPerception(StrictModel):
    background: Rgb = (17, 34, 42)
    bbox_line_thickness: SafeInt = 3
    image_dpi: SafeInt = 600
    lidar_other_color: Rgb = (92, 219, 149)
    bbox_gt_color: Rgb = (237, 255, 246)
    bbox_pred_color: Rgb = (164, 73, 148)


class BgSpawnRange(StrictModel):
    legacy_keys: ClassVar[frozenset[str]] = frozenset({"z_min", "z_max"})

    x_min: float = 0
    x_max: float = 500
    y_min: float = 0
    y_max: float = 500
    x_step: float = 3.5
    y_step: float = 15

    @model_validator(mode="before")
    @classmethod
    def _upgrade_legacy_steps(cls, value: Any) -> Any:
        """Old drafts stored the steps as z_min/z_max."""
        if not isinstance(value, dict):
            return value
        upgraded = dict(value)
        for legacy, current in (("z_min", "x_step"), ("z_max", "y_step")):
            legacy_value = upgraded.pop(legacy, None)
            if upgraded.get(current) is None and legacy_value is not None:
                upgraded[current] = legacy_value
        return upgraded


class OpenCdaSettings(StrictModel):
    use_multi_class_bp: bool = False
    bp_meta_path: SingleLine = "opencda/assets/blueprint_meta/bbx_stats_0912.json"
    bp_class_sample_prob: BlueprintClassWeights = Field(
        default_factory=BlueprintClassWeights
    )
    sumo_port: Port = 3000
    sumo_host: SingleLine = "sumo"
    sumo_gui: bool = True
    sumo_client_order: SafeInt = 1
    max_speed: float = 45
    tailgate_speed: float = 55
    speed_lim_dist: float = 5
    speed_decrease: float = 15
    safety_time: float = 4
    emergency_param: float = 0.4
    ignore_traffic_light: bool = True
    overtake_allowed: bool = True
    collision_time_ahead: float = 1.5
    sample_resolution: float = 2
    overtake_counter_recover: SafeInt = 35
    static_obstacle_avoidance_enabled: bool = False
    lidar_channels: SafeInt = 32
    lidar_range: float = 50
    lidar_points_per_second: SafeInt = 100_000
    lidar_rotation_frequency: float = 20
    lidar_upper_fov: float = 10
    lidar_lower_fov: float = -30
    lidar_visualize: bool = False
    vehicle_cam_num: SafeInt = 1
    perception_activate: bool = False
    localization_activate: bool = True
    localization_navigation_source: PositionSource = "estimated"
    enable_background_traffic: bool = False
    global_speed_perc: float = -100
    auto_lane_change: bool = False
    ignore_lights_percentage: float = 0
    bg_vehicle_num: SafeInt = 15
    bg_global_distance: float = 5
    bg_set_osm_mode: bool = True
    bg_ignore_signs_percentage: float = 0
    bg_ignore_walkers_percentage: float = 0
    rsu_perception_activate: bool = False
    rsu_lidar_channels: SafeInt = 32
    rsu_lidar_range: float = 50
    rsu_cam_num: SafeInt = 1
    rsu_camera_visualize: SafeInt = 0
    vehicle_camera_visualize: SafeInt = 0
    lidar_sim: LidarSim = Field(default_factory=LidarSim)
    local_planner: LocalPlanner = Field(default_factory=LocalPlanner)
    gnss_noise: GnssNoise = Field(default_factory=GnssNoise)
    vehicle_localization_debug_animation: bool = False
    localization_debug_x_scale: float = 1
    localization_debug_y_scale: float = 100
    vehicle_base_color: Rgb | None = None
    v2x_enabled: bool = True
    v2x_communication_range: float = 35
    v2x_position_source: PositionSource = "estimated"
    export_profile: Literal["standard", "aim_check"] = "standard"
    export_attacks: bool = True
    export_platoon_base: bool = False
    export_metrics: bool = False
    export_coop_perception: bool = False
    export_vehicle_behavior_services: bool = False
    export_world_client_host: bool = False
    world_client_host: SingleLine = "localhost"
    ignore_vehicles_percentage: float = 0
    random_left_lanechange_percentage: float = 0
    random_right_lanechange_percentage: float = 0
    map_manager: MapManager = Field(default_factory=MapManager)
    safety_manager: SafetyManager = Field(default_factory=SafetyManager)
    controller_pid: ControllerPid = Field(default_factory=ControllerPid)
    platoon_base: PlatoonBase = Field(default_factory=PlatoonBase)
    metrics: Metrics = Field(default_factory=Metrics)
    vehicle_behavior_services: VehicleBehaviorServices = Field(
        default_factory=VehicleBehaviorServices
    )
    coop_perception: CoopPerception = Field(default_factory=CoopPerception)
    bg_traffic_random: bool = False
    bg_spawn_range: BgSpawnRange = Field(default_factory=BgSpawnRange)

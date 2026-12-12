"""Sections of the OpenCDA config shared by the RSU and vehicle bases and lists."""

from collections.abc import Sequence
from typing import Any

from app.scenario_format.entities import CarSensing, Lidar
from app.scenario_format.settings.opencda import (
    ControllerPid,
    CoopPerception,
    Metrics,
    OpenCdaSettings,
    PlatoonBase,
    SafetyManager,
    VehicleBehaviorServices,
)

STEP_LENGTH = "${world.fixed_delta_seconds}"
DEFAULT_CAMERA_POSITIONS = (
    (2.5, 0, 1.0, 0),
    (0.0, 0.3, 1.8, 100),
    (0.0, -0.3, 1.8, -100),
    (-2.0, 0.0, 1.5, 180),
)


def pick(value: Any, fallback: Any) -> Any:
    return fallback if value is None else value


def present(**fields: Any) -> dict[str, Any]:
    """The fields that are set."""
    return {key: value for key, value in fields.items() if value is not None}


def camera(
    visualize: int,
    requested: int,
    positions: Sequence[Sequence[float]] | None = None,
) -> dict[str, Any]:
    positions = positions or DEFAULT_CAMERA_POSITIONS
    count = max(0, min(requested, len(DEFAULT_CAMERA_POSITIONS), len(positions)))
    result: dict[str, Any] = {"visualize": visualize, "num": count}
    if count > 0:
        result["positions"] = positions[:count]
    return result


def lidar(oc: OpenCdaSettings, channels: int, rng: float) -> dict[str, Any]:
    return {
        "visualize": oc.lidar_visualize,
        "channels": channels,
        "range": rng,
        "points_per_second": oc.lidar_points_per_second,
        "rotation_frequency": oc.lidar_rotation_frequency,
        "upper_fov": oc.lidar_upper_fov,
        "lower_fov": oc.lidar_lower_fov,
        **oc.lidar_sim.model_dump(),
    }


def localization(oc: OpenCdaSettings, *, vehicle: bool) -> dict[str, Any]:
    result: dict[str, Any] = {"activate": oc.localization_activate}
    if vehicle:
        result["navigation_source"] = oc.localization_navigation_source
    result["dt"] = STEP_LENGTH
    if vehicle and oc.export_metrics:
        warmup = oc.metrics.localization_trace_warmup
        result["metrics"] = {"metric_configs": {"trace": {"warmup_steps": warmup}}}
    gnss = oc.gnss_noise
    result["gnss"] = {
        "noise_alt_stddev": gnss.alt_stddev,
        "noise_lat_stddev": gnss.lat_stddev,
        "noise_lon_stddev": gnss.lon_stddev,
        "heading_direction_stddev": gnss.heading_direction_stddev,
        "speed_stddev": gnss.speed_stddev,
    }
    result["debug_helper"] = {
        "show_animation": vehicle and oc.vehicle_localization_debug_animation,
        "x_scale": oc.localization_debug_x_scale,
        "y_scale": oc.localization_debug_y_scale,
    }
    return result


def safety_manager(sm: SafetyManager) -> dict[str, Any]:
    # "dector" is how OpenCDA spells these keys.
    return {
        "print_message": sm.print_message,
        "collision_sensor": {
            "history_size": sm.collision_history_size,
            "col_thresh": sm.collision_col_thresh,
        },
        "stuck_dector": {
            "len_thresh": sm.stuck_len_thresh,
            "speed_thresh": sm.stuck_speed_thresh,
        },
        "offroad_dector": [],
        "traffic_light_detector": {
            "light_dist_thresh": sm.traffic_light_dist_thresh,
        },
    }


def controller(c: ControllerPid) -> dict[str, Any]:
    return {
        "type": c.type,
        "args": {
            "lat": {"k_p": c.lat_k_p, "k_d": c.lat_k_d, "k_i": c.lat_k_i},
            "lon": {"k_p": c.lon_k_p, "k_d": c.lon_k_d, "k_i": c.lon_k_i},
            "dynamic": c.dynamic,
            "dt": STEP_LENGTH,
            "max_brake": c.max_brake,
            "max_throttle": c.max_throttle,
            "max_steering": c.max_steering,
        },
    }


def vehicle_behavior_services(s: VehicleBehaviorServices) -> list[dict[str, str]]:
    return [
        {"type": service}
        for service, enabled in (
            ("self_informer", s.self_informer),
            ("movement_controller", s.movement_controller),
        )
        if enabled
    ]


def behavior_metrics(m: Metrics) -> dict[str, Any]:
    warmups = {
        "speed": m.behavior_speed_warmup,
        "acceleration": m.behavior_acceleration_warmup,
        "ttc": m.behavior_ttc_warmup,
        "hard_brake_count": m.behavior_hard_brake_warmup,
    }
    return {
        "metric_configs": {
            name: {"warmup_steps": warmup} for name, warmup in warmups.items()
        }
    }


def platoon_base(p: PlatoonBase, metrics: bool) -> dict[str, Any]:
    result = p.model_dump(
        exclude={"metric_time_gap_warmup", "metric_distance_gap_warmup"}
    )
    if metrics:
        result["metrics"] = {
            "metric_configs": {
                "time_gap": {"warmup_steps": p.metric_time_gap_warmup},
                "distance_gap": {"warmup_steps": p.metric_distance_gap_warmup},
            }
        }
    return result


def coop_perception(c: CoopPerception) -> dict[str, Any]:
    return {
        "background": c.background,
        "bbox_line_thickness": c.bbox_line_thickness,
        "image_dpi": c.image_dpi,
        "lidar_point_colors": {"other": c.lidar_other_color},
        "bbox_colors": {"gt": c.bbox_gt_color, "pred": c.bbox_pred_color},
    }


def cav_sensing_override(
    sensing: CarSensing | None, car_lidar: Lidar | None
) -> dict[str, Any] | None:
    s = sensing or CarSensing()
    # An empty override is treated as none: an empty 'perception' would wipe
    # the vehicle_base sensing in OpenCDA.
    if car_lidar is None and not s.model_dump(exclude_none=True):
        return None
    perception = present(
        activate=pick(s.perception_activate, True if car_lidar is not None else None)
    )
    camera_fields = present(visualize=s.camera_visualize, num=s.camera_num)
    if camera_fields:
        perception["camera"] = camera_fields
    lidar_fields = present(
        visualize=s.lidar_visualize,
        channels=pick(s.lidar_channels, car_lidar and car_lidar.channels),
        range=pick(s.lidar_range, car_lidar and car_lidar.range),
        rotation_frequency=car_lidar and car_lidar.rotation_frequency,
    )
    if lidar_fields:
        perception["lidar"] = lidar_fields
    return {"perception": perception}

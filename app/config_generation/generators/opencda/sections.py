"""Reusable OpenCDA YAML blocks (opencdaYamlSections.ts and helpers of opencda.ts).

Each function appends lines; `indent` is the prefix of the block's first line.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.scenario_format.entities import CarSensing, Lidar
from app.scenario_format.settings.opencda import (
    ControllerPid,
    CoopPerception,
    MapManager,
    Metrics,
    OpenCdaSettings,
    PlatoonBase,
    SafetyManager,
    VehicleBehaviorServices,
)
from app.config_generation.text import Lines
from app.config_generation.text import yaml_scalar as v

STEP_LENGTH = "${world.fixed_delta_seconds}"
DEFAULT_CAMERA_POSITIONS = (
    "[2.5, 0, 1.0, 0]",
    "[0.0, 0.3, 1.8, 100]",
    "[0.0, -0.3, 1.8, -100]",
    "[-2.0, 0.0, 1.5, 180]",
)


def pick(value: Any, fallback: Any) -> Any:
    """`value ?? fallback`."""
    return fallback if value is None else value


def optional_fields(
    lines: Lines, indent: str, fields: Iterable[tuple[str, Any]]
) -> None:
    """`key: value` for the values that are set (the editor's `!= null` checks)."""
    lines += [
        f"{indent}{key}: {v(value)}" for key, value in fields if value is not None
    ]


def flow(values: Iterable[Any], *, padded: bool = False) -> str:
    inner = ", ".join(v(item) for item in values)
    return f"[ {inner} ]" if padded else f"[{inner}]"


def camera(
    lines: Lines,
    indent: str,
    visualize: int,
    requested: int,
    positions: Sequence[Sequence[float]] | None = None,
) -> None:
    serialized = (
        [flow(position) for position in positions]
        if positions
        else list(DEFAULT_CAMERA_POSITIONS)
    )
    count = max(0, min(requested, len(DEFAULT_CAMERA_POSITIONS), len(serialized)))
    lines += [f"{indent}camera:", f"{indent}  visualize: {v(visualize)}"]
    lines.append(f"{indent}  num: {v(count)}")
    if count > 0:
        lines.append(f"{indent}  positions:")
        lines += [f"{indent}    - {position}" for position in serialized[:count]]


def localization(
    lines: Lines,
    indent: str,
    oc: OpenCdaSettings,
    *,
    activate: bool,
    show_animation: bool,
    metrics: bool,
    navigation_source: bool,
) -> None:
    gnss = oc.gnss_noise
    lines += [f"{indent}localization:", f"{indent}  activate: {v(activate)}"]
    if navigation_source:
        lines.append(
            f"{indent}  navigation_source: {v(oc.localization_navigation_source)}"
        )
    lines.append(f"{indent}  dt: {STEP_LENGTH}")
    if metrics:
        localization_metrics(lines, oc.metrics.localization_trace_warmup, f"{indent}  ")
    lines += [
        f"{indent}  gnss:",
        f"{indent}    noise_alt_stddev: {v(gnss.alt_stddev)}",
        f"{indent}    noise_lat_stddev: {v(gnss.lat_stddev)}",
        f"{indent}    noise_lon_stddev: {v(gnss.lon_stddev)}",
        f"{indent}    heading_direction_stddev: {v(gnss.heading_direction_stddev)}",
        f"{indent}    speed_stddev: {v(gnss.speed_stddev)}",
        f"{indent}  debug_helper:",
        f"{indent}    show_animation: {v(show_animation)}",
        f"{indent}    x_scale: {v(oc.localization_debug_x_scale)}",
        f"{indent}    y_scale: {v(oc.localization_debug_y_scale)}",
    ]


def map_manager(lines: Lines, mm: MapManager) -> None:
    lines += [
        "  map_manager:",
        f"    pixels_per_meter: {v(mm.pixels_per_meter)}",
        f"    raster_size: {flow(mm.raster_size)}",
        f"    lane_sample_resolution: {v(mm.lane_sample_resolution)}",
        f"    visualize: {v(mm.visualize)}",
        f"    activate: {v(mm.activate)}",
    ]


def safety_manager(lines: Lines, sm: SafetyManager) -> None:
    # "dector" is how OpenCDA spells these keys.
    lines += [
        "  safety_manager:",
        f"    print_message: {v(sm.print_message)}",
        "    collision_sensor:",
        f"      history_size: {v(sm.collision_history_size)}",
        f"      col_thresh: {v(sm.collision_col_thresh)}",
        "    stuck_dector:",
        f"      len_thresh: {v(sm.stuck_len_thresh)}",
        f"      speed_thresh: {v(sm.stuck_speed_thresh)}",
        "    offroad_dector: []",
        "    traffic_light_detector:",
        f"      light_dist_thresh: {v(sm.traffic_light_dist_thresh)}",
    ]


def controller(lines: Lines, c: ControllerPid) -> None:
    lines += [
        "  controller:",
        f"    type: {v(c.type)}",
        "    args:",
        "      lat:",
        f"        k_p: {v(c.lat_k_p)}",
        f"        k_d: {v(c.lat_k_d)}",
        f"        k_i: {v(c.lat_k_i)}",
        "      lon:",
        f"        k_p: {v(c.lon_k_p)}",
        f"        k_d: {v(c.lon_k_d)}",
        f"        k_i: {v(c.lon_k_i)}",
        f"      dynamic: {v(c.dynamic)}",
        f"      dt: {STEP_LENGTH}",
        f"      max_brake: {v(c.max_brake)}",
        f"      max_throttle: {v(c.max_throttle)}",
        f"      max_steering: {v(c.max_steering)}",
    ]


def v2x(lines: Lines, oc: OpenCdaSettings) -> None:
    lines += [
        "  v2x:",
        f"    enabled: {v(oc.v2x_enabled)}",
        f"    communication_range: {v(oc.v2x_communication_range)}",
        f"    position_source: {v(oc.v2x_position_source)}",
    ]


def vehicle_behavior_services(lines: Lines, s: VehicleBehaviorServices) -> None:
    lines.append("  behavior_services:")
    if s.self_informer:
        lines.append("    - type: self_informer")
    if s.movement_controller:
        lines.append("    - type: movement_controller")


def localization_metrics(lines: Lines, warmup: int, indent: str) -> None:
    lines += [
        f"{indent}metrics:",
        f"{indent}  metric_configs:",
        f"{indent}    trace:",
        f"{indent}      warmup_steps: {v(warmup)}",
    ]


def behavior_metrics(lines: Lines, m: Metrics) -> None:
    lines += ["    metrics:", "      metric_configs:"]
    for name, warmup in (
        ("speed", m.behavior_speed_warmup),
        ("acceleration", m.behavior_acceleration_warmup),
        ("ttc", m.behavior_ttc_warmup),
        ("hard_brake_count", m.behavior_hard_brake_warmup),
    ):
        lines += [f"        {name}:", f"          warmup_steps: {v(warmup)}"]


def platoon_base(lines: Lines, p: PlatoonBase, metrics: bool) -> None:
    lines += [
        "platoon_base:",
        f"  max_capacity: {v(p.max_capacity)}",
        f"  inter_gap: {v(p.inter_gap)}",
        f"  open_gap: {v(p.open_gap)}",
        f"  warm_up_speed: {v(p.warm_up_speed)}",
        f"  change_leader_speed: {v(p.change_leader_speed)}",
        f"  leader_speeds_profile: {flow(p.leader_speeds_profile, padded=True)}",
        f"  stage_duration: {v(p.stage_duration)}",
    ]
    if metrics:
        lines += [
            "  metrics:",
            "    metric_configs:",
            "      time_gap:",
            f"        warmup_steps: {v(p.metric_time_gap_warmup)}",
            "      distance_gap:",
            f"        warmup_steps: {v(p.metric_distance_gap_warmup)}",
        ]
    lines.append("")


def coop_perception(lines: Lines, c: CoopPerception) -> None:
    lines += [
        "cooperative_perception_visualization:",
        f"  background: {flow(c.background)}",
        f"  bbox_line_thickness: {v(c.bbox_line_thickness)}",
        f"  image_dpi: {v(c.image_dpi)}",
        "  lidar_point_colors:",
        f"    other: {flow(c.lidar_other_color)}",
        "  bbox_colors:",
        f"    gt: {flow(c.bbox_gt_color)}",
        f"    pred: {flow(c.bbox_pred_color)}",
        "",
    ]


def cav_sensing_override(
    lines: Lines, indent: str, sensing: CarSensing | None, lidar: Lidar | None
) -> None:
    s = sensing or CarSensing()
    # An empty override is treated as none; the editor printed an empty
    # 'perception:' that wiped the vehicle_base sensing in OpenCDA.
    if lidar is None and not s.model_dump(exclude_none=True):
        return
    lines += [f"{indent}sensing:", f"{indent}  perception:"]
    activate = pick(s.perception_activate, True if lidar is not None else None)
    optional_fields(lines, f"{indent}    ", [("activate", activate)])
    camera_fields = [("visualize", s.camera_visualize), ("num", s.camera_num)]
    if any(value is not None for _, value in camera_fields):
        lines.append(f"{indent}    camera:")
        optional_fields(lines, f"{indent}      ", camera_fields)
    lidar_fields = [
        ("visualize", s.lidar_visualize),
        ("channels", pick(s.lidar_channels, lidar.channels if lidar else None)),
        ("range", pick(s.lidar_range, lidar.range if lidar else None)),
        ("rotation_frequency", lidar.rotation_frequency if lidar else None),
    ]
    if any(value is not None for _, value in lidar_fields):
        lines.append(f"{indent}    lidar:")
        optional_fields(lines, f"{indent}      ", lidar_fields)


def yaml_mapping(lines: Lines, indent: str, mapping: Mapping[str, Any]) -> None:
    """A free-form mapping in block style (attack definitions)."""
    for key, value in mapping.items():
        name = v(key)
        if isinstance(value, list):
            if not value:
                lines.append(f"{indent}{name}: []")
            else:
                lines.append(f"{indent}{name}:")
                _yaml_list(lines, f"{indent}  ", value)
        elif isinstance(value, Mapping):
            if not value:
                lines.append(f"{indent}{name}: {{}}")
            else:
                lines.append(f"{indent}{name}:")
                yaml_mapping(lines, f"{indent}  ", value)
        else:
            lines.append(f"{indent}{name}: {v(value)}")


def _yaml_list(lines: Lines, indent: str, items: list[Any]) -> None:
    if not items:
        lines.append(f"{indent}[]")
        return
    for item in items:
        if isinstance(item, Mapping):
            if not item:
                lines.append(f"{indent}- {{}}")
                continue
            lines.append(f"{indent}-")
            yaml_mapping(lines, f"{indent}  ", item)
        elif isinstance(item, list):
            lines.append(f"{indent}-")
            _yaml_list(lines, f"{indent}  ", item)
        else:
            lines.append(f"{indent}- {v(item)}")

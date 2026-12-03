"""Settings of the network, traffic and channel simulators."""

from typing import Literal


from pydantic import Field, field_validator

from app.scenario_format.base import Port, SafeInt, SingleLine, StrictModel, V2xProtocol


class OmnetSettings(StrictModel):
    tx_power: float = 20
    bitrate: float = 6
    beaconing_interval: float = 100
    max_interf_dist: float = 2600
    protocol: V2xProtocol = "ITS-G5"

    @field_validator("protocol")
    @classmethod
    def _dsrc_is_its_g5(cls, value: str) -> str:
        # The frontend has always exported DSRC as ITS-G5.
        return "ITS-G5" if value == "DSRC" else value


class ArterySettings(StrictModel):
    middleware_update_interval: float = 100
    datetime: SingleLine = "2024-06-01 12:00:00"
    sumo_config: SingleLine = "scenario.sumocfg"
    sumo_step_length: float = 0.1
    sumo_seed: SafeInt = 42
    cam_interval_min: float = 100
    cam_interval_max: float = 1000
    denm_enabled: bool = True
    cp_service_enabled: bool = False
    rsu_cam_enabled: bool = True
    rsu_denm_enabled: bool = True


class SumoVehicleType(StrictModel):
    id: SingleLine
    minGap: float
    tau: float
    vClass: SingleLine
    carFollowModel: SingleLine
    speedFactor: SingleLine
    color: SingleLine | None = None
    accel: float | None = None


def _default_vehicle_types() -> list[SumoVehicleType]:
    return [
        SumoVehicleType(
            id="vType_0",
            minGap=2,
            tau=0.4,
            vClass="passenger",
            carFollowModel="IDMM",
            speedFactor="normc(1.00,0.00)",
        )
    ]


class SumoNetworkRef(StrictModel):
    """An uploaded SUMO network (.net.xml), stored by content hash."""

    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    file_name: SingleLine


class SumoSettings(StrictModel):
    scenario_name: SingleLine = "scenario"
    full_output: bool = False
    vtypes: list[SumoVehicleType] = Field(default_factory=_default_vehicle_types)
    network: SumoNetworkRef | None = None
    """None: the map's built-in network, if the backend has one."""


class SionnaSettings(StrictModel):
    carrier_frequency: float = 5.9e9
    max_depth: SafeInt = 5
    num_samples: SafeInt = 1_000_000
    los: bool = True
    reflection: bool = True
    diffraction: bool = True
    scattering: bool = False


class CapiExtraConfig(StrictModel):
    name: SingleLine
    path_loss_type: SingleLine
    small_scale_variations: bool
    visualization: bool


def _default_capi_extra_configs() -> list[CapiExtraConfig]:
    return [
        CapiExtraConfig(
            name="gemv2",
            path_loss_type="Gemv2",
            small_scale_variations=False,
            visualization=True,
        )
    ]


class CapiSettings(StrictModel):
    address: SingleLine = "tcp://*:7777"
    client_id: SafeInt = 1
    traci_hostname: SingleLine = "sumo"
    traci_port: Port = 3000
    network: SingleLine = "artery.inet.World"
    cmdenv_express_mode: bool = False
    cmdenv_output_file: SingleLine = ".cmdenv-log"
    scalar_recording: bool = False
    vector_recording: bool = False
    capi_log_level: Literal["debug", "info", "warn", "error"] = "debug"
    middleware_update_interval: float = 0.1
    datetime: SingleLine = "2013-06-01 12:35:00"
    carrier_frequency: SingleLine = "5.9 GHz"
    tx_power: SingleLine = "200 mW"
    channel_number: SafeInt = 180
    ca_service_enabled: bool = True
    ca_service_port: Port = 2001
    cosim_service_enabled: bool = True
    cosim_service_port: Port = 2002
    cosim_filter_pattern: SingleLine = "(cav|rsu)-.*"
    extra_configs: list[CapiExtraConfig] = Field(
        default_factory=_default_capi_extra_configs
    )


class MpcSettings(StrictModel):
    NX: SafeInt = 4
    NU: SafeInt = 2
    T: SafeInt = 3
    T_aug: SafeInt = 30
    dist_stop: float = 1.5
    speed_stop: float = 0.5
    time_max: SafeInt = 500
    iter_max: SafeInt = 5
    target_speed: float = 10
    n_ind: SafeInt = 10
    dt: float = 0.1
    d_dist: float = 1
    du_res: float = 0.25
    Qf: tuple[float, float, float, float] = (5, 5, 0, 20)
    R: tuple[float, float] = (0.01, 5.8)
    Rd: tuple[float, float] = (0.01, 10.1)
    RF: float = 3.3
    RB: float = 0.8
    W: float = 2.4
    wd_ratio: float = 0.7
    WB: float = 2.5
    TR: float = 0.44
    TW: float = 0.7
    steer_deg: float = 60
    steer_change_deg: float = 30
    speed_max_kph: float = 55
    speed_min_kph: float = -20
    acceleration_max: float = 1

import { writeFileSync, mkdirSync } from 'node:fs';
import { defaultSimConfig, mergeSimConfigWithDefaults } from './simulationConfig.ts';
import { useGenerateSumoCfg, useGenerateRouXml, generatePolyXml, getSumoNetFilename } from './sumo.ts';
import { generateCarlaYaml } from './carla.ts';
import { generateArteryConfig } from './artery.ts';
import { generateOmnetConfig } from './omnet.ts';
import { useGenerateCAPIomnetIni, useGenerateCAPIServicesXml, generateCAPISensorsXml } from './capi.ts';
import { generateMPCConfig } from './mpc.ts';
import { generateSionnaConfig } from './sionna.ts';

const out = './golden';
mkdirSync(out, { recursive: true });
const cfg = mergeSimConfigWithDefaults({});
const cars = [
  { id: 'c0', x: 1.25, y: -2.5, z: 0.3, color: 'f0', model: '', scale: 1, rotation: Math.PI / 2, speed: 0, sumo_edges: 'e1 e2', sumo_depart: 1, sumo_vtype: 'vType_0', sumo_stop: { lane: 'e2_0', startPos: 1, endPos: 5.5, duration: 10 } },
  { id: 'c1', x: 10, y: 20, z: 0, color: 'ff00ff', model: 'vehicle.audi.a2', scale: 1, rotation: 0, speed: 0, sumo_depart_lane: 'best', sumo_depart_pos: 3 },
];
const points = [{ id: 'p0', carId: 'c0', x: 5.125, y: 6, z: 0 }, { id: 'p1', carId: 'c1', x: 30, y: 20, z: 0 }];
const routes = { c1: { edges: 'a b', depart: { edgeId: 'a', laneId: 'a_0', laneIndex: 0, pos: 3.125, distance: 0 }, arrival: { edgeId: 'b', laneId: 'b_1', laneIndex: 1, pos: 9.995, distance: 0 }, warnings: [] } };
const rsus = [
  { id: 'r0', name: 'RSU A', x: 1.25, y: 2.75, z: 3, tx_power: 23, frequency: 5.9e9, range: 300, protocol: 'ITS-G5', network_protocol: 'GeoNetworking', antenna_type: 'isotropic', antenna_height: 5, antenna_gain: 0, polarization: 'vertical', mimo_rows: 1, mimo_columns: 1, element_spacing: 0.5, azimuth: 45, tilt: 0, cam_interval: 100, beacon_interval: 100, scenario: '' },
  { id: 'r1', name: '', x: 0, y: 0, z: 0, tx_power: 20, frequency: 5.9e9, range: 500, protocol: 'C-V2X' },
];
const peds = [{ id: 'd0', x: 1.05, y: 2, z: 0, speed: 1.2, cross_factor: 0.5, is_invincible: false, tx_power: 10, frequency: 5.9e9, protocol: 'DSRC', beacon_interval: 1000 }];
const buildings = [{ id: 'b0', name: '', x: 0.0078125, y: 1, z: 0, width: 20, depth: 10, height: 15, scale: 1, rotation: 0, material: 'glass' }, { id: 'b1', name: 'Tower', x: 5, y: 5, z: 0, height: 30, scale: 1, rotation: 0, material: 'concrete' }];
const w = (n: string, s: string) => writeFileSync(`${out}/${n}`, s);
w('default.sumocfg', useGenerateSumoCfg(defaultSimConfig as any));
w('full_output_named.sumocfg', useGenerateSumoCfg({ ...cfg, sumo: { ...cfg.sumo, full_output: true }, carla: { ...cfg.carla, map: 'Town01' } } as any, 'dir/My Run.SUMOCFG'));
w('sample.rou.xml', useGenerateRouXml(cfg as any, cars as any, routes as any));
w('empty.rou.xml', useGenerateRouXml(cfg as any, [] as any));
w('sample.poly.xml', generatePolyXml(buildings as any, { x: 100, y: 200 }));
w('empty.poly.xml', generatePolyXml([]));
w('net_filename.txt', ['Town01', ' maps/Town05.xodr ', 'x.net.xml', '', 'a/b.NET.XML'].map(getSumoNetFilename).join('\n'));
w('default_empty.carla.yaml', generateCarlaYaml(cfg as any, [], [], []));
w('sample.carla.yaml', generateCarlaYaml(cfg as any, cars as any, rsus as any, points as any));
w('default_empty.artery.ini', generateArteryConfig(cfg as any, []));
w('sample.artery.ini', generateArteryConfig(cfg as any, rsus as any, peds as any));
w('default_empty.omnetpp.ini', generateOmnetConfig(cfg as any, [], []));
w('sample.omnetpp.ini', generateOmnetConfig(cfg as any, rsus as any, cars as any, peds as any));
w('default.capi.omnet.ini', useGenerateCAPIomnetIni(cfg as any));
w('noextra.capi.omnet.ini', useGenerateCAPIomnetIni({ ...cfg, capi: { ...cfg.capi, extra_configs: [] } } as any));
w('default.services.xml', useGenerateCAPIServicesXml(cfg as any));
w('none.services.xml', useGenerateCAPIServicesXml({ ...cfg, capi: { ...cfg.capi, ca_service_enabled: false, cosim_service_enabled: false } } as any));
w('sensors.xml', generateCAPISensorsXml());
w('default.mpc_config.yaml', generateMPCConfig(cfg as any));
w('default_empty.sionna_config.json', JSON.stringify(generateSionnaConfig(cfg as any, [], [], []), null, 2));
w('sample.sionna_config.json', JSON.stringify(generateSionnaConfig(cfg as any, rsus as any, buildings as any, cars as any, peds as any), null, 2));
// Non-default settings and entities for the generators ported in the backend's
// test_simple_generators.py; the same inputs are golden/custom.json.
const custom = mergeSimConfigWithDefaults({
  sim_duration: 12.5,
  omnet: { tx_power: 17.5, bitrate: 12, beaconing_interval: 250, max_interf_dist: 1234.5, protocol: 'C-V2X' },
  artery: { middleware_update_interval: 50, datetime: '2025-01-02 03:04:05', sumo_config: 'run/my.sumocfg', sumo_step_length: 0.05, sumo_seed: 7, cam_interval_min: 200, cam_interval_max: 900, denm_enabled: false, cp_service_enabled: true, rsu_cam_enabled: false, rsu_denm_enabled: true },
  sionna: { carrier_frequency: 28e9, max_depth: 3, num_samples: 5000, los: false, reflection: true, diffraction: false, scattering: true },
  carla: { map: 'osm-area.viewer', weather_preset: 'WetSunset', synchronous_mode: false, fixed_delta_seconds: 0.025, client_port: 2005, seed: 0, traffic_manager_port: 8005, num_vehicles: 3, num_pedestrians: 0, sensors: { camera: false, lidar: true, radar: true, gnss: false, imu: true }, lidar_channels: 64, lidar_range: 120.5, camera_fov: 100 },
  capi: { address: 'tcp://0.0.0.0:9999', client_id: 2, traci_hostname: 'localhost', traci_port: 3001, network: 'cavise.World', cmdenv_express_mode: true, cmdenv_output_file: 'log.txt', scalar_recording: true, vector_recording: true, capi_log_level: 'warn', middleware_update_interval: 0.05, datetime: '2020-01-01 00:00:00', carrier_frequency: '5.89 GHz', tx_power: '100 mW', channel_number: 178, ca_service_enabled: false, ca_service_port: 3002, cosim_service_enabled: true, cosim_service_port: 3003, cosim_filter_pattern: 'cav-.*', extra_configs: [{ name: 'gemv2', path_loss_type: 'Gemv2', small_scale_variations: false, visualization: true }, { name: 'freespace', path_loss_type: 'FreeSpace', small_scale_variations: true, visualization: false }] },
  mpc: { NX: 5, NU: 3, T: 6, T_aug: 40, dist_stop: 2.25, speed_stop: 0.125, time_max: 600, iter_max: 8, target_speed: 12.5, n_ind: 4, dt: 0.05, d_dist: 0.5, du_res: 0.1, Qf: [1, 2.5, 0, 30], R: [0.5, 6], Rd: [0.25, 7], RF: 4.1, RB: 1.2, W: 2, wd_ratio: 0.65, WB: 2.9, TR: 0.5, TW: 0.8, steer_deg: 45, steer_change_deg: 25.5, speed_max_kph: 80, speed_min_kph: -10, acceleration_max: 2.5 },
} as any);
const customCars = [...cars, { id: 'c2', x: -3.125, y: 7.775, z: 0.005, color: 'ABCDEF', model: 'vehicle.mini.cooper_s', scale: 1, rotation: -0.5, speed: 30 }];
const customPoints = [...points, { id: 'p2', carId: 'c2', x: 1, y: 2, z: 0 }, { id: 'p3', carId: 'c2', x: -4.005, y: 8.125, z: 0.5 }];
const customRsus = [...rsus, { id: 'r2', name: 'Junction-2: east', x: -12.345, y: 1000.05, z: 0.05, tx_power: 30.5, frequency: 5.89e9, range: 750, protocol: 'DSRC', network_protocol: 'BTP', antenna_type: 'dipole', antenna_height: 12.5, antenna_gain: 3, polarization: 'horizontal', mimo_rows: 2, mimo_columns: 4, element_spacing: 0.75, azimuth: -30.25, tilt: 15, cam_interval: 250, beacon_interval: 500, scenario: '' }];
const customPeds = [...peds, { id: 'd1', x: -3.25, y: 0.45, z: 1.15, speed: 1.5, cross_factor: 0.1, is_invincible: true, tx_power: 12.5, frequency: 5.8e9, protocol: 'C-V2X', beacon_interval: 250 }];
const customBuildings = [...buildings, { id: 'b2', name: '', x: -1.005, y: 2.675, z: 0.125, width: 8.5, depth: 4, height: 12.25, scale: 1, rotation: 0, material: 'brick' }];
w('custom.carla.yaml', generateCarlaYaml(custom, customCars as any, customRsus as any, customPoints as any));
w('custom.omnetpp.ini', generateOmnetConfig(custom, customRsus as any, customCars as any, customPeds as any));
w('custom.artery.ini', generateArteryConfig(custom, customRsus as any, customPeds as any));
w('custom.capi.omnet.ini', useGenerateCAPIomnetIni(custom));
w('custom.services.xml', useGenerateCAPIServicesXml(custom));
w('custom.mpc_config.yaml', generateMPCConfig(custom));
w('custom.sionna_config.json', JSON.stringify(generateSionnaConfig(custom, customRsus as any, customBuildings as any, customCars as any, customPeds as any), null, 2));
console.log('ok');

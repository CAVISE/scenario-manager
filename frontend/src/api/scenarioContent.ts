import { nanoid } from 'nanoid';
import type { Building } from '@/entities/building';
import type { Pedestrian } from '@/entities/pedestrian';
import type { RSU } from '@/entities/roadside-unit';
import type { Car, Lidar, Point } from '@/entities/vehicle';
import type { SimulationConfig } from '@scenario-export';
import type {
  Coordinate3D,
  MapOffsets,
} from '@/shared/types/coordinateTransformTypes';
import { getGroupedByCarId, groupByCarId } from '@/shared/utils/groupByCarId';

export const SCENARIO_FORMAT_VERSION = 2;

type Stored<T extends { id: string }> = Omit<T, 'id'> & { id?: string };
type StoredLidar = Omit<Lidar, 'id' | 'carId'>;

type GroupItems = {
  car: Stored<Car> & { points: Coordinate3D[]; lidars: StoredLidar[] };
  RSU: Stored<RSU>;
  building: Stored<Building>;
  pedestrian: Stored<Pedestrian>;
};

export type ContentGroup = {
  [V in keyof GroupItems]: { vehicle: V; path: GroupItems[V][] };
}[keyof GroupItems];

/**
 * The scenario as the backend stores it (`app/scenario_format`, format 2):
 * the editor's own objects plus the simulation settings. The backend builds
 * every simulator config from it.
 */
export type ScenarioContent = {
  format_version: typeof SCENARIO_FORMAT_VERSION;
  scenario_text: ContentGroup[];
  settings: SimulationConfig;
  /** libOpenDRIVE x_offs/y_offs of the map the objects were placed on. */
  map_offsets?: MapOffsets;
};

/** The scene objects as the editor store keeps them. */
export type SceneObjects = {
  cars: Car[];
  points: Point[];
  lidars: Lidar[];
  RSUs: RSU[];
  buildings: Building[];
  pedestrians: Pedestrian[];
};

export function toScenarioContent(
  scene: SceneObjects & { simConfig: SimulationConfig },
  mapOffsets: MapOffsets | null
): ScenarioContent {
  const pointsByCar = groupByCarId(scene.points);
  const lidarsByCar = groupByCarId(scene.lidars);
  const groups: ContentGroup[] = [
    {
      vehicle: 'car',
      path: scene.cars.map((car) => ({
        ...car,
        points: getGroupedByCarId(pointsByCar, car.id).map(toPosition),
        lidars: getGroupedByCarId(lidarsByCar, car.id).map(toStoredLidar),
      })),
    },
    { vehicle: 'RSU', path: scene.RSUs },
    { vehicle: 'building', path: scene.buildings },
    { vehicle: 'pedestrian', path: scene.pedestrians },
  ];
  return {
    format_version: SCENARIO_FORMAT_VERSION,
    scenario_text: groups.filter((group) => group.path.length > 0),
    settings: scene.simConfig,
    // Without offsets the backend keeps the stored ones or reads the map.
    ...(mapOffsets && { map_offsets: mapOffsets }),
  };
}

/** The objects of stored content; ids and RSU names are kept unless
 * missing or repeated. */
export function fromScenarioContent(content: ScenarioContent): SceneObjects {
  const scene: SceneObjects = {
    cars: [],
    points: [],
    lidars: [],
    RSUs: [],
    buildings: [],
    pedestrians: [],
  };
  const taken = new Set<string>();
  const idOf = (stored?: string) => {
    const id = stored && !taken.has(stored) ? stored : nanoid();
    taken.add(id);
    return id;
  };
  // RSU names reach CARLA and Sionna configs, so they must be unique too.
  const names = new Set(
    content.scenario_text.flatMap((group) =>
      group.vehicle === 'RSU' ? group.path.map((rsu) => rsu.name) : []
    )
  );
  const usedNames = new Set<string>();
  const nameOf = (stored: string) => {
    let name = stored;
    for (let n = 1; !name || usedNames.has(name); n += 1) {
      const candidate = `rsu_${n}`;
      if (!names.has(candidate) && !usedNames.has(candidate)) name = candidate;
    }
    usedNames.add(name);
    return name;
  };
  for (const group of content.scenario_text) {
    if (group.vehicle === 'car') {
      for (const { points, lidars, ...stored } of group.path) {
        const carId = idOf(stored.id);
        scene.cars.push({ ...stored, id: carId });
        for (const point of points) {
          scene.points.push({ ...point, id: nanoid(), carId });
        }
        for (const lidar of lidars) {
          scene.lidars.push({ ...lidar, id: nanoid(), carId });
        }
      }
    } else if (group.vehicle === 'RSU') {
      for (const rsu of group.path) {
        scene.RSUs.push({ ...rsu, name: nameOf(rsu.name), id: idOf(rsu.id) });
      }
    } else if (group.vehicle === 'building') {
      for (const item of group.path) {
        scene.buildings.push({ ...item, id: idOf(item.id) });
      }
    } else {
      for (const item of group.path) {
        scene.pedestrians.push({ ...item, id: idOf(item.id) });
      }
    }
  }
  return scene;
}

function toPosition({ x, y, z }: Coordinate3D): Coordinate3D {
  return { x, y, z };
}

function toStoredLidar({
  x,
  y,
  z,
  rotation,
  range,
  channels,
  rotation_frequency,
}: Lidar): StoredLidar {
  return { x, y, z, rotation, range, channels, rotation_frequency };
}

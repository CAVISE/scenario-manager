import { createBuilding } from '@/entities/building';
import { createPedestrian } from '@/entities/pedestrian';
import { createRsu } from '@/entities/roadside-unit';
import { createCar, createLidar } from '@/entities/vehicle';
import { defaultSimConfig } from '@scenario-export';
import {
  toScenarioContent,
  type SceneObjects,
  type ScenarioContent,
} from '../scenarioContent';

/** A scene with one of every object, made by the editor's factories. */
export const sampleScene = (): SceneObjects => ({
  cars: [
    {
      ...createCar({
        id: 'car-1',
        x: 1,
        y: 2,
        z: 0,
        model: 'vehicle.audi.a2',
        color: 'ff00ff',
      }),
      rotation: 1.25,
      opencda_v2x: { enabled: true, communication_range: 45 },
    },
  ],
  points: [
    { id: 'p-1', carId: 'car-1', x: 5, y: 6, z: 0 },
    { id: 'p-2', carId: 'car-1', x: 7, y: 8, z: 0 },
  ],
  lidars: [createLidar({ id: 'l-1', carId: 'car-1', x: 0, y: 0, z: 2 })],
  RSUs: [createRsu({ id: 'r-1', name: 'rsu_1', x: 3, y: 4, z: 0 })],
  buildings: [createBuilding({ id: 'b-1', name: 'b', x: 0, y: 1, z: 0 })],
  pedestrians: [createPedestrian({ id: 'w-1', x: 1, y: 1, z: 0 })],
});

/** Content as the editor saves it; the backend returns it with any
 * missing defaults filled in. */
export const scenarioContent = (
  scene: Partial<SceneObjects> = {}
): ScenarioContent =>
  toScenarioContent(
    {
      cars: [],
      points: [],
      lidars: [],
      RSUs: [],
      buildings: [],
      pedestrians: [],
      simConfig: defaultSimConfig,
      ...scene,
    },
    null
  );

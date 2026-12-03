import { describe, it, expect, vi, beforeEach } from 'vitest';

const {
  fetchQueryMock,
  getScenarioMock,
  resolveXodrMock,
  workspacePreferences,
} = vi.hoisted(() => ({
  fetchQueryMock: vi.fn(),
  getScenarioMock: vi.fn(),
  resolveXodrMock: vi
    .fn()
    .mockResolvedValue('<?xml version="1.0"?><OpenDRIVE></OpenDRIVE>'),
  workspacePreferences: { alignVehiclesToRoute: false },
}));

vi.mock(
  '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository',
  async (importOriginal) => {
    const mod =
      await importOriginal<
        typeof import('@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository')
      >();
    return {
      ...mod,
      resolveXodrTextForSimulation: resolveXodrMock,
      resolveRuntimeXodrTextForSimulation: resolveXodrMock,
      getStoredXodrName: vi.fn(() => 'Town10HD.xodr'),
    };
  }
);

vi.mock('@/api/queryClient', () => ({
  queryClient: { fetchQuery: fetchQueryMock },
}));

vi.mock('@editor/hooks/useApiHooks/useScenarioQueries', () => ({
  scenarioKeys: { detail: (id: string) => ['scenario', id] },
  useScenarioCreateMutation: () => ({}),
  useScenarioPatchMutation: () => ({}),
  useScenarioDeleteMutation: () => ({}),
}));
vi.mock('@/api/scenarios', () => ({
  scenariosApi: {
    get: getScenarioMock,
    delete: vi.fn().mockResolvedValue({ scenario_id: 'sc-1' }),
  },
}));
vi.mock('@editor/hooks/useApiHooks/useSimulationMutation', () => ({
  useStartSimulationMutation: () => ({}),
}));
vi.mock('@/api/errors', () => ({
  getApiErrorMessage: vi.fn((_err, fallback) => Promise.resolve(fallback)),
}));
vi.mock('@/store/ui/useWorkspacePreferences', () => ({
  useWorkspacePreferences: {
    getState: () => workspacePreferences,
  },
}));

type CarItem = Record<string, unknown> & { id: string };
type PointItem = Record<string, unknown> & { id: string; carId?: string };
type BuildingItem = Record<string, unknown> & {
  id: string;
  x: number;
  y: number;
  z: number;
};
type PedestrianItem = Record<string, unknown> & { id: string };
type RSUItem = Record<string, unknown> & { id: string };
type LidarItem = Record<string, unknown> & { id: string };

const createStoreState = () => {
  const state = {
    cars: [] as CarItem[],
    points: [] as PointItem[],
    buildings: [] as BuildingItem[],
    pedestrians: [] as PedestrianItem[],
    RSUs: [] as RSUItem[],
    lidars: [] as LidarItem[],
    Scenario: { id: '', name: '', weather: '' } as Record<string, unknown>,
    selectedIds: [] as string[],
    sceneExplicitlyCleared: false,
    simConfig: undefined as unknown,
    simulationSession: {
      phase: 'idle',
      runId: null,
      status: null,
      error: null,
      startedAt: null,
    },
    addCar: vi.fn(),
    updateCar: vi.fn(),
    addPoint: vi.fn(),
    addLidar: vi.fn(),
    updateLidar: vi.fn(),
    addRSU: vi.fn(),
    updateRSU: vi.fn(),
    addPedestrian: vi.fn(),
    updatePedestrian: vi.fn(),
    addBuilding: vi.fn(),
    updateBuilding: vi.fn(),
    removeCar: vi.fn(),
    removeAllRSUs: vi.fn(),
    removeRSU: vi.fn(),
    removePoint: vi.fn(),
    removeBuilding: vi.fn(),
    removePedestrian: vi.fn(),
    updateScenario: vi.fn(),
    removeAllCars: vi.fn(),
    removeAllBuildings: vi.fn(),
    removeAllPedestrians: vi.fn(),
    addCarsBatch: vi.fn(),
    addRSUsBatch: vi.fn(),
    addPedestriansBatch: vi.fn(),
    addBuildingsBatch: vi.fn(),
    addPointsBatch: vi.fn(),
    addLidarsBatch: vi.fn(),
    setSceneExplicitlyCleared: vi.fn(),
    updateSimulationSession: vi.fn(),
    clearHistory: vi.fn(),
    clearDeletionHistory: vi.fn(),
    markScenarioClean: vi.fn(),
  };

  state.addCarsBatch.mockImplementation((carsToAdd: Array<unknown>) => {
    const ids = carsToAdd.map((_, index) => `car-${index + 1}`);
    state.cars = carsToAdd.map((car, index) => ({
      id: `car-${index + 1}`,
      ...(car as Record<string, unknown>),
    })) as CarItem[];
    return ids;
  });

  state.addRSUsBatch.mockImplementation((rsusToAdd: Array<unknown>) => {
    state.RSUs = rsusToAdd.map((rsu, index) => ({
      id: `rsu-${index + 1}`,
      ...(rsu as Record<string, unknown>),
    })) as RSUItem[];
    return state.RSUs.map((r) => r.id);
  });

  state.addPedestriansBatch.mockImplementation((pedsToAdd: Array<unknown>) => {
    state.pedestrians = pedsToAdd.map((ped, index) => ({
      id: `ped-${index + 1}`,
      ...(ped as Record<string, unknown>),
    })) as PedestrianItem[];
    return state.pedestrians.map((p) => p.id);
  });

  state.addBuildingsBatch.mockImplementation(
    (buildingsToAdd: Array<unknown>) => {
      state.buildings = buildingsToAdd.map((bld, index) => ({
        id: `b-${index + 1}`,
        ...(bld as Record<string, unknown>),
      })) as BuildingItem[];
      return state.buildings.map((b) => b.id);
    }
  );

  state.addPointsBatch.mockImplementation((pointsToAdd: Array<unknown>) => {
    const ids = pointsToAdd.map((_, index) => `point-${index + 1}`);
    state.points = pointsToAdd.map((pt, index) => ({
      id: `point-${index + 1}`,
      ...(pt as Record<string, unknown>),
    })) as PointItem[];
    return ids;
  });

  state.addLidarsBatch.mockImplementation((lidarsToAdd: Array<unknown>) => {
    const ids = lidarsToAdd.map((_, index) => `lidar-${index + 1}`);
    state.lidars = lidarsToAdd.map((lidar, index) => ({
      id: `lidar-${index + 1}`,
      ...(lidar as Record<string, unknown>),
    })) as LidarItem[];
    return ids;
  });

  state.addCar.mockImplementation((x: number, y: number, z: number) => {
    const id = `car-${state.cars.length + 1}`;
    state.cars.push({ id, x, y, z } as CarItem);
    return id;
  });
  state.updateCar.mockImplementation(
    (id: string, patch: Record<string, unknown>) => {
      const target = state.cars.find((item) => item.id === id);
      if (target) Object.assign(target, patch);
    }
  );
  state.addPoint.mockImplementation(
    (carId: string, x: number, y: number, z: number) => {
      const id = `point-${state.points.length + 1}`;
      state.points.push({ id, carId, x, y, z } as PointItem);
      return id;
    }
  );
  state.addLidar.mockImplementation(
    (carId: string, x: number, y: number, z: number) => {
      const id = `lidar-${state.lidars.length + 1}`;
      state.lidars.push({ id, carId, x, y, z } as LidarItem);
      return id;
    }
  );
  state.updateLidar.mockImplementation(
    (id: string, patch: Record<string, unknown>) => {
      const target = state.lidars.find((item) => item.id === id);
      if (target) Object.assign(target, patch);
    }
  );
  state.addRSU.mockImplementation((x: number, y: number, z: number) => {
    const id = `rsu-${state.RSUs.length + 1}`;
    state.RSUs.push({ id, x, y, z } as RSUItem);
    return id;
  });
  state.updateRSU.mockImplementation(
    (id: string, patch: Record<string, unknown>) => {
      const target = state.RSUs.find((item) => item.id === id);
      if (target) Object.assign(target, patch);
    }
  );
  state.addPedestrian.mockImplementation((x: number, y: number, z: number) => {
    const id = `ped-${state.pedestrians.length + 1}`;
    state.pedestrians.push({ id, x, y, z } as PedestrianItem);
    return id;
  });
  state.updatePedestrian.mockImplementation(
    (id: string, patch: Record<string, unknown>) => {
      const target = state.pedestrians.find((item) => item.id === id);
      if (target) Object.assign(target, patch);
    }
  );
  state.addBuilding.mockImplementation((x: number, y: number, z: number) => {
    const id = `b-${state.buildings.length + 1}`;
    state.buildings.push({ id, x, y, z } as BuildingItem);
    return id;
  });
  state.updateBuilding.mockImplementation(
    (id: string, patch: Record<string, unknown>) => {
      const target = state.buildings.find((item) => item.id === id);
      if (target) Object.assign(target, patch);
    }
  );
  state.removeAllRSUs.mockImplementation(() => {
    state.RSUs = [];
  });
  state.removeAllCars.mockImplementation(() => {
    state.cars = [];
  });
  state.removeAllBuildings.mockImplementation(() => {
    state.buildings = [];
  });
  state.removeAllPedestrians.mockImplementation(() => {
    state.pedestrians = [];
  });

  return state;
};

const storeState = createStoreState();

const VALID_XODR = '<?xml version="1.0"?><OpenDRIVE></OpenDRIVE>';

const resetStore = () => {
  storeState.cars = [];
  storeState.points = [];
  storeState.buildings = [];
  storeState.pedestrians = [];
  storeState.RSUs = [];
  storeState.lidars = [];
  storeState.Scenario = { id: '', name: '', weather: '' };
  storeState.selectedIds = [];
  storeState.simConfig = undefined;
  storeState.sceneExplicitlyCleared = false;
  workspacePreferences.alignVehiclesToRoute = false;

  [
    storeState.addCar,
    storeState.updateCar,
    storeState.addPoint,
    storeState.addLidar,
    storeState.updateLidar,
    storeState.addRSU,
    storeState.updateRSU,
    storeState.addPedestrian,
    storeState.updatePedestrian,
    storeState.addBuilding,
    storeState.updateBuilding,
    storeState.removeCar,
    storeState.removeAllRSUs,
    storeState.removeRSU,
    storeState.removePoint,
    storeState.removeBuilding,
    storeState.removePedestrian,
    storeState.updateScenario,
    storeState.setSceneExplicitlyCleared,
    storeState.removeAllCars,
    storeState.removeAllBuildings,
    storeState.removeAllPedestrians,
    storeState.addCarsBatch,
    storeState.addRSUsBatch,
    storeState.addPedestriansBatch,
    storeState.addBuildingsBatch,
    storeState.addPointsBatch,
    storeState.addLidarsBatch,
    storeState.markScenarioClean,
  ].forEach((mock) => mock.mockClear());
};

vi.mock('@/store', () => ({
  useEditorStore: {
    getState: () => storeState,
    setState: vi.fn((patch: unknown) => {
      const nextState =
        typeof patch === 'function'
          ? (patch as (state: typeof storeState) => Partial<typeof storeState>)(
              storeState
            )
          : patch;

      Object.assign(storeState, nextState);
    }),
  },
}));

import {
  handleCreate,
  handleDelete,
  handleLoad,
  handlePatch,
  handleRunSimulation,
} from './scenario.handlers';
import { scenarioGroupsFromPayload } from '@/api/scenarioRequest';
import { ScenarioGroup } from '@/api/types/IScenarioTypes';
import {
  useScenarioCreateMutation,
  useScenarioPatchMutation,
  useScenarioDeleteMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import { useEditorStore } from '@/store';
import {
  Car,
  Point,
  Lidar,
  RSU,
  Building,
  Pedestrian,
  Scenario,
} from '@/store/types/useEditorStoreTypes';
import { buildScenarioPayload } from './scenario.load.handler';

beforeEach(() => {
  vi.clearAllMocks();
  fetchQueryMock.mockReset();
  getScenarioMock.mockReset();
  resolveXodrMock.mockReset();
  resolveXodrMock.mockResolvedValue(VALID_XODR);
  resetStore();
});

describe('handleLoad regression', () => {
  it('keeps the name from the scenario API detail after restoring scene objects', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario_id: 'named-1',
      scenario_name: 'Scenario visible to the user',
      file_: VALID_XODR,
      scenario: {
        scenario_text: [{ vehicle: 'car', path: [{ x: 1, y: 2, z: 0 }] }],
      },
    });

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'named-1',
      setNotice: vi.fn(),
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(storeState.updateScenario).toHaveBeenCalledWith(
      expect.objectContaining({
        id: 'named-1',
        name: 'Scenario visible to the user',
      })
    );
    expect(storeState.updateScenario).not.toHaveBeenCalledWith(
      expect.objectContaining({ name: '' })
    );
  });

  it('includes route alignment in the clean state after loading', async () => {
    workspacePreferences.alignVehiclesToRoute = true;
    fetchQueryMock.mockResolvedValue({
      scenario_id: 'route-alignment-1',
      file_: VALID_XODR,
      scenario: {
        scenario_text: [
          {
            vehicle: 'car',
            path: [
              {
                x: 0,
                y: 0,
                z: 0,
                rotation: 0,
                points: [{ x: 10, y: 0, z: 0 }],
              },
            ],
          },
        ],
      },
    });

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'route-alignment-1',
      setNotice: vi.fn(),
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(storeState.updateCar).toHaveBeenCalledWith('car-1', {
      rotation: Math.PI / 2,
    });
    expect(storeState.markScenarioClean).toHaveBeenCalledAfter(
      storeState.updateCar
    );
  });

  it('handles all vehicle types: car, pedestrian, RSU', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'full-1',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'car',
            path: [
              {
                x: 10,
                y: 0,
                z: 10,
                model: 'audi',
                color: 'FF0000',
                sumo_edges: '27 26',
                points: [{ x: 1, y: 1 }],
              },
            ],
          },
          { vehicle: 'pedestrian', path: [{ x: 5, y: 0, z: 5, speed: 1.5 }] },
          { vehicle: 'RSU', path: [{ x: 20, y: 0, z: 20, frequency: 5.9 }] },
        ],
      },
    });

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'full-1',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addCarsBatch).toHaveBeenCalled();
    expect(storeState.addPedestriansBatch).toHaveBeenCalled();
    expect(storeState.addRSUsBatch).toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been uploaded.',
      'success'
    );
    expect(loadFile).toHaveBeenCalled();
  });

  it('handles a missing building model without crashing', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 's1',
        name_of_scenario: 'Scenario 1',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'building',
            path: [{ x: 1, y: 2, z: 3, height: 10, material: 'concrete' }],
          },
        ],
      },
    });

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 's1',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addBuildingsBatch).toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been uploaded.',
      'success'
    );
    expect(loadFile).toHaveBeenCalled();
  });

  it('loads the stored map when opening a mapless scenario from the editor URL', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario_id: 'mapless-1',
      file_: null,
      scenario: { scenario_text: [] },
    });
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      text: () => Promise.resolve(VALID_XODR),
    });
    vi.stubGlobal('fetch', fetchMock);
    const loadFile = vi.fn().mockResolvedValue(true);

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'mapless-1',
      setNotice: vi.fn(),
      updateSceneGraph: vi.fn(),
      loadFile,
      initializeMapWhenMissing: true,
    });

    expect(fetchMock).toHaveBeenCalledWith('./Town10HD.xodr');
    expect(loadFile).toHaveBeenCalledWith(VALID_XODR, true, 'Town10HD.xodr');
    vi.unstubAllGlobals();
  });
});

describe('buildScenarioPayload', () => {
  it('uses store values when they are present', () => {
    storeState.Scenario = { id: 'sc-1', name: 'My Scenario', weather: 'Rain' };

    const payload = buildScenarioPayload();

    expect(payload.scenario_id).toBe('sc-1');
    expect(payload.name_of_scenario).toBe('My Scenario');
  });

  it('sets scenario_id to null when id is empty', () => {
    storeState.Scenario = { id: '', name: 'Test', weather: 'Fog' };

    const payload = buildScenarioPayload();

    expect(payload.scenario_id).toBeNull();
  });

  it('sets name_of_scenario to null when name is empty', () => {
    storeState.Scenario = { id: '', name: '', weather: '' };

    const payload = buildScenarioPayload();

    expect(payload.name_of_scenario).toBeNull();
  });

  it('maps cars with their points and lidars filtered by carId', () => {
    storeState.cars = [
      {
        id: 'car-1',
        x: 1,
        y: 2,
        z: 3,
        model: 'audi',
        color: 'FF0000',
        scale: 1,
        rotation: 1.57,
        sumo_depart: 1.5,
        sumo_depart_lane: 'best',
        sumo_depart_pos: 12,
        sumo_max_speed: 20,
        sumo_edges: '27 26 -35.0.00',
        sumo_vtype: 'vType_0',
        sumo_stop: {
          lane: '26_0',
          startPos: 5,
          endPos: 10,
          duration: 2,
        },
      } as Car,
    ];
    storeState.points = [
      { id: 'p-1', carId: 'car-1', x: 10, y: 20, z: 0 } as Point,
      { id: 'p-2', carId: 'other', x: 99, y: 99, z: 0 } as Point,
    ];
    storeState.lidars = [
      {
        id: 'l-1',
        carId: 'car-1',
        x: 0,
        y: 1,
        z: 2,
        rotation: 0,
        range: 50,
        channels: 16,
        rotation_frequency: 10,
      } as Lidar,
    ];
    storeState.selectedIds = ['car-1'];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const carGroup = scenario.find((g) => g.vehicle === 'car')!;
    const carPath = carGroup.path[0];

    expect(carPath.model).toBe('audi');
    expect(carPath.color).toBe(0xff0000);
    expect(carPath.rotation).toBe(Math.floor(1.57 * 57.32));
    expect(carPath.selected).toBe(true);
    expect(carPath).toMatchObject({
      sumo_depart: 1.5,
      sumo_depart_lane: 'best',
      sumo_depart_pos: 12,
      sumo_max_speed: 20,
      sumo_edges: '27 26 -35.0.00',
      sumo_vtype: 'vType_0',
      sumo_stop: {
        lane: '26_0',
        startPos: 5,
        endPos: 10,
        duration: 2,
      },
    });
    expect(carPath.points).toHaveLength(1);
    expect(carPath.points![0]).toMatchObject({ id: 0, x: 10, y: 20, z: 0 });
    expect(carPath.lidars).toHaveLength(1);
    expect(carPath.lidars![0].channels).toBe(16);
  });

  it('marks car as not selected when id does not match selectedIds', () => {
    storeState.cars = [
      {
        id: 'car-2',
        x: 0,
        y: 0,
        z: 0,
        model: 'bmw',
        color: '000000',
        scale: 1,
        rotation: 0,
      } as Car,
    ];
    storeState.selectedIds = ['car-1'];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const carGroup = scenario.find((g) => g.vehicle === 'car')!;
    const carPath = carGroup.path[0];

    expect(carPath.selected).toBe(false);
  });

  it('maps RSU fields correctly', () => {
    storeState.RSUs = [
      {
        x: 5,
        y: 6,
        z: 7,
        tx_power: 20,
        frequency: 5.9e9,
        range: 100,
        protocol: 'ITS-G5',
        scenario: undefined,
      } as Partial<RSU> as RSU,
    ];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const rsuGroup = scenario.find((g) => g.vehicle === 'RSU')!;
    const rsuPath = rsuGroup.path[0];

    expect(rsuPath.x).toBe(5);
    expect(rsuPath.tx_power).toBe(20);
    expect(rsuPath.protocol).toBe('ITS-G5');
    expect(rsuPath.scenario).toBeNull();
  });

  it('sets RSU scenario to null when undefined', () => {
    storeState.RSUs = [
      {
        id: 'rsu-2',
        x: 0,
        y: 0,
        z: 0,
        tx_power: 10,
        frequency: 5.9e9,
        range: 50,
        protocol: 'DSRC',
        scenario: undefined,
      } as Partial<RSU> as RSU,
    ];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const rsuGroup = scenario.find((g) => g.vehicle === 'RSU')!;
    const rsuPath = rsuGroup.path[0];
    expect(rsuPath.scenario).toBeNull();
  });

  it('maps building fields correctly', () => {
    storeState.buildings = [
      {
        id: 'b-1',
        x: 1,
        y: 2,
        z: 3,
        height: 10,
        material: 'concrete',
      } as Building,
    ];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const buildingGroup = scenario.find((g) => g.vehicle === 'building')!;
    const building = buildingGroup.path[0];

    expect(building.id).toBe('b-1');
    expect(building.height).toBe(10);
    expect(building.material).toBe('concrete');
  });

  it('maps pedestrian fields correctly', () => {
    storeState.pedestrians = [
      {
        id: 'ped-1',
        x: 3,
        y: 4,
        z: 0,
        speed: 1.2,
        cross_factor: 0.5,
        is_invincible: false,
        tx_power: 10,
        frequency: 5.9e9,
        protocol: 'DSRC',
        beacon_interval: 1000,
      } as Pedestrian,
    ];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const pedGroup = scenario.find((g) => g.vehicle === 'pedestrian')!;
    const ped = pedGroup.path[0];

    expect(ped.id).toBe('ped-1');
    expect(ped.speed).toBe(1.2);
    expect(ped.is_invincible).toBe(false);
    expect(ped.beacon_interval).toBe(1000);
  });

  it('returns empty path arrays when store collections are empty', () => {
    expect(
      scenarioGroupsFromPayload(buildScenarioPayload().scenario)
    ).toHaveLength(0);
  });

  it('calls scenariosApi.get via queryFn', async () => {
    getScenarioMock.mockResolvedValue({
      scenario: { scenario_id: 'q-1', file_: VALID_XODR, scenario_text: [] },
    });

    fetchQueryMock.mockImplementation(
      ({ queryFn }: { queryFn: () => unknown }) => queryFn()
    );

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'q-1',
      setNotice: vi.fn(),
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(getScenarioMock).toHaveBeenCalledWith('q-1');
  });

  it('defaults car rotation to 0 when rotation is undefined', () => {
    storeState.cars = [
      {
        x: 0,
        y: 0,
        z: 0,
        model: 'vw',
        color: '000000',
        scale: 1,
        rotation: undefined,
      } as Partial<Car> as Car,
    ];

    const payload = buildScenarioPayload();
    const scenario = payload.scenario as ScenarioGroup[];
    const carGroup = scenario.find((g) => g.vehicle === 'car')!;
    const carPath = carGroup.path[0];
    expect(carPath.rotation).toBe(0);
  });
});

describe('handleCreate', () => {
  it('calls mutateAsync and sets success notice', async () => {
    storeState.Scenario = { id: 'sc-new', name: 'Saved scenario', weather: '' };
    const setNotice = vi.fn();
    const createMutation = {
      mutateAsync: vi.fn().mockResolvedValue({}),
    } as unknown as ReturnType<typeof useScenarioCreateMutation>;

    await handleCreate(setNotice, createMutation);

    expect(createMutation.mutateAsync).toHaveBeenCalledWith(
      expect.objectContaining({
        scenarioIdInput: 'sc-new',
        payload: expect.objectContaining({
          scenario_id: 'sc-new',
          name_of_scenario: 'Saved scenario',
        }),
      })
    );
    expect(storeState.updateScenario).not.toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith('Scenario saved.', 'success');
  });

  it('resolves id from server response when none was provided locally', async () => {
    storeState.Scenario = { id: '', name: 'Saved scenario', weather: '' };
    const setNotice = vi.fn();
    const createMutation = {
      mutateAsync: vi.fn().mockResolvedValue({ scenario_id: 'srv-id' }),
    } as unknown as ReturnType<typeof useScenarioCreateMutation>;

    await handleCreate(setNotice, createMutation);
    expect(storeState.updateScenario).toHaveBeenCalledWith({
      id: 'srv-id',
    });
  });

  it('shows validation message without calling mutate', async () => {
    storeState.Scenario = { id: '', name: '', weather: '' };
    const setNotice = vi.fn();
    const createMutation = {
      mutateAsync: vi.fn(),
    } as unknown as ReturnType<typeof useScenarioCreateMutation>;

    await handleCreate(setNotice, createMutation);
    expect(createMutation.mutateAsync).not.toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith(
      'Scenario name is required.',
      'warning'
    );
  });

  it('sets error notice when mutateAsync throws', async () => {
    storeState.Scenario = { id: '', name: 'Saved scenario', weather: '' };
    const setNotice = vi.fn();
    const createMutation = {
      mutateAsync: vi.fn().mockRejectedValue(new Error('network error')),
    } as unknown as ReturnType<typeof useScenarioCreateMutation>;

    await handleCreate(setNotice, createMutation);

    expect(setNotice).toHaveBeenCalledWith(
      expect.stringContaining('Failed to save scenario.'),
      'error'
    );
  });
});

describe('handlePatch', () => {
  it('returns early when hasId is false', async () => {
    const setNotice = vi.fn();

    await handleLoad({
      hasId: false,
      scenarioIdInput: 'sc-1',
      setNotice,
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(fetchQueryMock).not.toHaveBeenCalled();
    expect(setNotice).not.toHaveBeenCalled();
  });

  it('does not perform building rendering itself', async () => {
    const setNotice = vi.fn();
    const patchMutation = {
      mutateAsync: vi.fn().mockResolvedValue({}),
    } as unknown as ReturnType<typeof useScenarioPatchMutation>;

    await handlePatch(setNotice, 'sc-1', true, patchMutation);

    expect(patchMutation.mutateAsync).toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been updated.',
      'success'
    );
  });

  it('updatePedestrian with wrong id leaves pedestrians unchanged', () => {
    storeState.pedestrians = [
      {
        id: 'ped-1',
        x: 3,
        y: 4,
        z: 0,
        speed: 1.2,
        cross_factor: 0.5,
        is_invincible: false,
        tx_power: 10,
        frequency: 5.9e9,
        protocol: 'DSRC',
        beacon_interval: 1000,
      } as Pedestrian,
    ];

    useEditorStore.getState().updatePedestrian('wrong-id', { speed: 99 });

    expect(useEditorStore.getState().pedestrians[0].speed).toBe(1.2);
  });

  it('calls mutateAsync with trimmed id and sets success notice', async () => {
    const setNotice = vi.fn();
    const patchMutation = {
      mutateAsync: vi.fn().mockResolvedValue({}),
    } as unknown as ReturnType<typeof useScenarioPatchMutation>;

    await handlePatch(setNotice, '  sc-1  ', true, patchMutation);

    expect(patchMutation.mutateAsync).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'sc-1' })
    );
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been updated.',
      'success'
    );
  });

  it.each(['traffic-light', undefined] as const)(
    'restores RSU model %s and saves it again',
    async (model) => {
      fetchQueryMock.mockResolvedValue({
        scenario: {
          scenario_id: 'rsu-update',
          file_: VALID_XODR,
          scenario_text: [
            {
              vehicle: 'RSU',
              path: [
                {
                  x: 1,
                  y: 2,
                  z: 3,
                  tx_power: 30,
                  frequency: 5.9e9,
                  range: 300,
                  protocol: 'ITS-G5',
                  scenario: 'my-scenario',
                  model,
                },
              ],
            },
          ],
        },
      });

      const setNotice = vi.fn();
      const loadFile = vi.fn();
      const updateSceneGraph = vi.fn();

      await handleLoad({
        hasId: true,
        scenarioIdInput: 'rsu-update',
        setNotice,
        updateSceneGraph,
        loadFile,
      });

      expect(storeState.addRSUsBatch).toHaveBeenCalledWith([
        expect.objectContaining({ model: model ?? 'hydrant' }),
      ]);
      const { buildScenarioPayload } = await import('./scenario.load.handler');
      const payload = buildScenarioPayload();
      expect(payload.scenario).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            vehicle: 'RSU',
            path: [expect.objectContaining({ model: model ?? 'hydrant' })],
          }),
        ])
      );
    }
  );

  it('skips updateRSU when RSUs is empty after addRSU', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'rsu-skip',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'RSU',
            path: [
              {
                x: 0,
                y: 0,
                z: 0,
                tx_power: 23,
                frequency: 5.9e9,
                range: 500,
                protocol: 'ITS-G5',
                scenario: '',
              },
            ],
          },
        ],
      },
    });

    storeState.RSUs = [];

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'rsu-skip',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addRSUsBatch).toHaveBeenCalled();
  });

  it('skips updateRSU when added RSU is not found', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'rsu-skip',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'RSU',
            path: [
              {
                x: 0,
                y: 0,
                z: 0,
                tx_power: 23,
                frequency: 5.9e9,
                range: 500,
                protocol: 'ITS-G5',
                scenario: '',
              },
            ],
          },
        ],
      },
    });

    storeState.RSUs = [];

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'rsu-skip',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addRSUsBatch).toHaveBeenCalled();
  });

  it('sets error notice when mutateAsync throws', async () => {
    const setNotice = vi.fn();
    const patchMutation = {
      mutateAsync: vi.fn().mockRejectedValue(new Error('fail')),
    } as unknown as ReturnType<typeof useScenarioPatchMutation>;

    await handlePatch(setNotice, 'sc-1', true, patchMutation);

    expect(setNotice).toHaveBeenCalledWith(
      expect.stringContaining('Failed to update the scenario.'),
      'error'
    );
  });
});

describe('handleDelete', () => {
  it('returns early when hasId is false', async () => {
    const setNotice = vi.fn();
    const deleteMutation = {
      mutateAsync: vi.fn(),
    } as unknown as ReturnType<typeof useScenarioDeleteMutation>;

    await handleDelete(setNotice, 'sc-1', false, deleteMutation);

    expect(deleteMutation.mutateAsync).not.toHaveBeenCalled();
  });

  it('calls mutateAsync with trimmed id and sets success notice', async () => {
    const setNotice = vi.fn();
    const deleteMutation = {
      mutateAsync: vi.fn(),
    } as unknown as ReturnType<typeof useScenarioDeleteMutation>;

    await handleDelete(setNotice, '  sc-1  ', true, deleteMutation);

    expect(deleteMutation.mutateAsync).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'sc-1' })
    );
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been deleted.',
      'success'
    );
  });

  it('sets error notice when mutateAsync throws', async () => {
    const setNotice = vi.fn();
    const deleteMutation = {
      mutateAsync: vi.fn().mockRejectedValue(new Error('fail')),
    } as unknown as ReturnType<typeof useScenarioDeleteMutation>;

    await handleDelete(setNotice, 'sc-1', true, deleteMutation);

    expect(setNotice).toHaveBeenCalledWith(
      expect.stringContaining('Failed to delete scenario.'),
      'error'
    );
  });
});

describe('handleRunSimulation', () => {
  it('calls mutate with correct payload and triggers onSuccess', async () => {
    storeState.Scenario = {
      id: 'sc-1',
      name: 'Test',
      weather: 'Rain',
    } as unknown as Scenario;
    storeState.cars = [
      {
        id: 'car-1',
        x: 0,
        y: 0,
        z: 0,
        model: 'car',
        color: '00ff00',
        scale: 1,
        rotation: 0,
      } as Car,
    ];
    storeState.points = [
      { id: 'p-1', carId: 'car-1', x: 1, y: 0, z: 0 } as Point,
    ];
    const setNotice = vi.fn();
    const startMutation = {
      mutate: vi.fn((_, { onSuccess }) => onSuccess()),
    } as unknown as ReturnType<typeof useStartSimulationMutation>;

    await handleRunSimulation(setNotice, 'sc-1', startMutation);

    expect(startMutation.mutate).toHaveBeenCalledWith(
      expect.objectContaining({
        scenario_id: 'sc-1',
        scenario_name: 'Test',
      }),
      expect.any(Object)
    );
    expect(setNotice).toHaveBeenCalledWith(
      'The simulation has started.',
      'success'
    );
  });

  it('falls back to scenarioIdInput when store id is empty', async () => {
    storeState.Scenario = {
      id: '',
      name: 'Test',
      weather: '',
    } as unknown as Scenario;
    storeState.cars = [
      {
        id: 'car-1',
        x: 0,
        y: 0,
        z: 0,
        model: 'car',
        color: '00ff00',
        scale: 1,
        rotation: 0,
      } as Car,
    ];
    storeState.points = [
      { id: 'p-1', carId: 'car-1', x: 1, y: 0, z: 0 } as Point,
    ];
    const setNotice = vi.fn();
    const startMutation = {
      mutate: vi.fn((_, { onSuccess }) => onSuccess()),
    } as unknown as ReturnType<typeof useStartSimulationMutation>;

    await handleRunSimulation(setNotice, '  sc-fallback  ', startMutation);

    expect(startMutation.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ scenario_id: 'sc-fallback' }),
      expect.any(Object)
    );
  });

  it('sets error notice when mutate triggers onError', async () => {
    storeState.Scenario = {
      id: 'sc-1',
      name: 'Test',
      weather: 'Rain',
    } as unknown as Scenario;
    storeState.cars = [
      {
        id: 'car-1',
        x: 0,
        y: 0,
        z: 0,
        model: 'car',
        color: '00ff00',
        scale: 1,
        rotation: 0,
      } as Car,
    ];
    storeState.points = [
      { id: 'p-1', carId: 'car-1', x: 1, y: 0, z: 0 } as Point,
    ];
    const setNotice = vi.fn();
    const startMutation = {
      mutate: vi.fn((_, { onError }) => onError(new Error('sim error'))),
    } as unknown as ReturnType<typeof useStartSimulationMutation>;

    await handleRunSimulation(setNotice, 'sc-1', startMutation);

    await vi.waitFor(() => {
      expect(setNotice).toHaveBeenCalledWith(
        expect.stringContaining('Failed to start simulation.'),
        'error'
      );
    });
  });
});

describe('handleLoad - building handling', () => {
  it('adds building to store when scene and model are not needed', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'b-scene-1',
        name_of_scenario: 'Building Scene',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'building',
            path: [{ x: 1, y: 2, z: 3, height: 5, material: 'brick' }],
          },
        ],
      },
    });

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'b-scene-1',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addBuildingsBatch).toHaveBeenCalled();
    expect(updateSceneGraph).toHaveBeenCalled();
    expect(setNotice).toHaveBeenCalledWith(
      'The scenario has been uploaded.',
      'success'
    );
    expect(loadFile).toHaveBeenCalled();
  });

  it('skips building already present in store', async () => {
    const buildingId = 'b-existing';

    storeState.buildings = [{ id: buildingId, x: 1, y: 2, z: 3 }] as Building[];

    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'b-skip-1',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'building',
            path: [{ x: 1, y: 2, z: 3 }],
          },
        ],
      },
    });

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'b-skip-1',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addBuildingsBatch).toHaveBeenCalled();
    expect(loadFile).toHaveBeenCalled();
  });

  it('sets error notice when fetchQuery throws', async () => {
    fetchQueryMock.mockRejectedValue(new Error('fetch failed'));
    const setNotice = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'bad-id',
      setNotice,
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(setNotice).toHaveBeenCalledWith('Failed to load scenario.', 'error');
  });

  it('returns early when hasId is false', async () => {
    const setNotice = vi.fn();

    await handleLoad({
      hasId: false,
      scenarioIdInput: 'sc-1',
      setNotice,
      updateSceneGraph: vi.fn(),
      loadFile: vi.fn(),
    });

    expect(fetchQueryMock).not.toHaveBeenCalled();
    expect(setNotice).not.toHaveBeenCalled();
  });

  it('processes car lidars and calls updateLidar', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'lidar-test',
        file_: VALID_XODR,
        scenario_text: [
          {
            vehicle: 'car',
            path: [
              {
                x: 0,
                y: 0,
                z: 0,
                model: 'car',
                color: 'ffffff',
                points: [],
                lidars: [
                  {
                    x: 0,
                    y: 1,
                    z: 2,
                    rotation: 45,
                    range: 100,
                    channels: 32,
                    rotation_frequency: 20,
                  },
                ],
              },
            ],
          },
        ],
      },
    });

    const setNotice = vi.fn();
    const loadFile = vi.fn();
    const updateSceneGraph = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'lidar-test',
      setNotice,
      updateSceneGraph,
      loadFile,
    });

    expect(storeState.addLidarsBatch).toHaveBeenCalled();
    expect(storeState.addCarsBatch).toHaveBeenCalled();
    expect(loadFile).toHaveBeenCalled();
  });

  it('handles setStep when provided without xodr (loadFile not called)', async () => {
    fetchQueryMock.mockResolvedValue({
      scenario: {
        scenario_id: 'step-test',
        scenario_text: [],
      },
    });

    const setStep = vi.fn();
    const setNotice = vi.fn();
    const loadFile = vi.fn();

    await handleLoad({
      hasId: true,
      scenarioIdInput: 'step-test',
      setNotice,
      updateSceneGraph: vi.fn(),
      loadFile,
      setStep,
    });

    expect(setStep).toHaveBeenCalledWith('map');
    expect(setStep).toHaveBeenCalledWith('done');
    expect(loadFile).not.toHaveBeenCalled();
  });
});

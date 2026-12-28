import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { queryClient } from '@/api/queryClient';
import {
  sampleScene,
  scenarioContent,
} from '@/api/tests/scenarioContentFixture';
import type { ScenarioDetail } from '@/api/types/IScenarioTypes';
import type { StartSimulationResponse } from '@/api/types/simulationTypes';
import { hasUnsavedScenarioChanges } from '@/shared/lib/scenarioDraftFingerprint';
import { useEditorStore } from '@/store';
import { defaultSimConfig } from '@scenario-export';
import type {
  useScenarioCreateMutation,
  useScenarioPatchMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';
import type { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import { handleLoad } from './scenarioLoadHandler';
import { saveScenario } from './scenarioCrudHandlers';
import { handleRunSimulation, scenarioDraftCheck } from './simulationHandlers';

const mocks = vi.hoisted(() => ({ getScenario: vi.fn(), carlaXodr: vi.fn() }));

vi.mock('@/api/scenarios', () => ({
  scenariosApi: { get: mocks.getScenario },
}));
vi.mock(
  '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository',
  async (importOriginal) => ({
    ...(await importOriginal<
      typeof import('@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository')
    >()),
    fetchCarlaOnlyXodr: mocks.carlaXodr,
  })
);

const VALID_XODR = '<?xml version="1.0"?><OpenDRIVE></OpenDRIVE>';

const detail = (fields: Partial<ScenarioDetail> = {}): ScenarioDetail => ({
  scenario_id: 'sc-1',
  revision: 2,
  name_of_scenario: 'Stored scenario',
  description: 'Stored note',
  file_: VALID_XODR,
  map: null,
  content: scenarioContent(),
  ...fields,
});

const load = (options: Partial<Parameters<typeof handleLoad>[0]> = {}) => {
  const setNotice = vi.fn();
  const loadFile = vi.fn().mockResolvedValue(true);
  const done = handleLoad({
    hasId: true,
    scenarioIdInput: 'sc-1',
    setNotice,
    updateSceneGraph: vi.fn(),
    loadFile,
    ...options,
  });
  return { done, setNotice, loadFile };
};

beforeEach(() => {
  useEditorStore.setState(useEditorStore.getInitialState(), true);
  queryClient.clear();
  localStorage.clear();
  mocks.carlaXodr.mockResolvedValue(undefined);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('handleLoad', () => {
  it("restores the stored scenario's details and objects", async () => {
    const scene = sampleScene();
    mocks.getScenario.mockResolvedValue(
      detail({ content: scenarioContent(scene) })
    );

    const { done, setNotice, loadFile } = load();

    expect(await done).toBe(true);
    expect(mocks.getScenario).toHaveBeenCalledWith('sc-1');
    expect(loadFile).toHaveBeenCalledWith(VALID_XODR, true, undefined);
    const state = useEditorStore.getState();
    expect(state.Scenario).toMatchObject({
      id: 'sc-1',
      revision: 2,
      name: 'Stored scenario',
      description: 'Stored note',
      file_: VALID_XODR,
    });
    expect(state.cars).toEqual(scene.cars);
    expect(state.RSUs).toEqual(scene.RSUs);
    expect(state.buildings).toEqual(scene.buildings);
    expect(state.pedestrians).toEqual(scene.pedestrians);
    expect(hasUnsavedScenarioChanges(state)).toBe(false);
    expect(setNotice).toHaveBeenCalledWith('The scenario has been uploaded.');
  });

  it('restores the saved settings but takes the map from the map column', async () => {
    const settings = {
      ...defaultSimConfig,
      sim_duration: 30,
      carla: { ...defaultSimConfig.carla, map: 'Town05', seed: 7 },
    };
    mocks.getScenario.mockResolvedValue(
      detail({ content: { ...scenarioContent(), settings } })
    );
    await load().done;
    expect(useEditorStore.getState().simConfig).toMatchObject({
      sim_duration: 30,
      carla: { map: defaultSimConfig.carla.map, seed: 7 },
    });

    mocks.getScenario.mockResolvedValue(
      detail({ map: 'Town04', content: { ...scenarioContent(), settings } })
    );
    await load().done;
    expect(useEditorStore.getState().simConfig.carla.map).toBe('Town04');
    expect(localStorage.getItem('cached_xodr_name')).toBe('Town04.xodr');
  });

  it('loads the stored map when opening a mapless scenario from the editor URL', async () => {
    mocks.getScenario.mockResolvedValue(detail({ file_: null }));
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      text: () => Promise.resolve(VALID_XODR),
    });
    vi.stubGlobal('fetch', fetchMock);

    const { done, setNotice, loadFile } = load({
      initializeMapWhenMissing: true,
    });

    expect(await done).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith('./Town03.xodr');
    expect(loadFile).toHaveBeenCalledWith(VALID_XODR, true, 'Town03.xodr');
    expect(setNotice).toHaveBeenCalledWith('The scenario has been uploaded.');
  });

  it('finishes the loading steps of a scenario without a map', async () => {
    mocks.getScenario.mockResolvedValue(detail({ file_: null }));
    const setStep = vi.fn();

    const { done, loadFile } = load({ setStep });

    expect(await done).toBe(true);
    expect(setStep.mock.calls).toEqual([['map'], ['done']]);
    expect(loadFile).not.toHaveBeenCalled();
  });

  it('reports a scenario that cannot be fetched', async () => {
    mocks.getScenario.mockRejectedValue(new Error('Scenario not found.'));

    const { done, setNotice } = load();

    expect(await done).toBe(false);
    expect(setNotice).toHaveBeenCalledWith('Scenario not found.');
  });
});

describe('saveScenario', () => {
  const mutations = (response: object | Error) => {
    const mutateAsync = vi.fn(() =>
      response instanceof Error
        ? Promise.reject(response)
        : Promise.resolve(response)
    );
    return {
      createMutation: { mutateAsync } as unknown as ReturnType<
        typeof useScenarioCreateMutation
      >,
      patchMutation: { mutateAsync } as unknown as ReturnType<
        typeof useScenarioPatchMutation
      >,
      mutateAsync,
    };
  };

  it('creates a draft without a revision and keeps what it got back', async () => {
    useEditorStore.getState().updateScenario({ id: 'draft-1', name: 'New' });
    useEditorStore.getState().addRSU(0, 0, 0);
    const notify = vi.fn();
    const { mutateAsync, ...save } = mutations({
      scenario_id: 'sc-1',
      revision: 1,
    });

    const saved = await saveScenario({ notify, mapOffsets: null, ...save });

    expect(saved).toEqual({ id: 'sc-1', revision: 1 });
    expect(mutateAsync).toHaveBeenCalledWith(
      expect.objectContaining({ scenarioIdInput: 'draft-1' })
    );
    const state = useEditorStore.getState();
    expect(state.Scenario).toMatchObject({ id: 'sc-1', revision: 1 });
    expect(hasUnsavedScenarioChanges(state)).toBe(false);
    expect(notify).toHaveBeenCalledWith('Scenario saved.');
  });

  it('patches a saved revision and reports dropped fields', async () => {
    useEditorStore.getState().updateScenario({ id: 'sc-1', revision: 3 });
    const notify = vi.fn();
    const { mutateAsync, ...save } = mutations({
      scenario_id: 'sc-1',
      revision: 4,
      warning: 'Ignored unknown fields: settings.old',
    });

    const saved = await saveScenario({ notify, mapOffsets: null, ...save });

    expect(saved).toEqual({ id: 'sc-1', revision: 4 });
    expect(mutateAsync).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'sc-1' })
    );
    expect(notify).toHaveBeenCalledWith(
      'The scenario has been updated. Ignored unknown fields: settings.old'
    );
  });

  it('reports a failed save and keeps the scenario unsaved', async () => {
    useEditorStore.getState().updateScenario({ id: 'sc-1', revision: 3 });
    useEditorStore.getState().addRSU(0, 0, 0);
    const notify = vi.fn();
    const { createMutation, patchMutation } = mutations(new Error(''));

    const saved = await saveScenario({
      notify,
      mapOffsets: null,
      createMutation,
      patchMutation,
    });

    expect(saved).toBeNull();
    const state = useEditorStore.getState();
    expect(state.Scenario.revision).toBe(3);
    expect(hasUnsavedScenarioChanges(state)).toBe(true);
    expect(notify).toHaveBeenCalledWith(
      'Failed to save the scenario.',
      'error'
    );
  });
});

describe('handleRunSimulation', () => {
  const saved = { id: 'sc-1', revision: 4 };
  const started: StartSimulationResponse = {
    status: 'started',
    map: 'Town05',
    run_id: 'run-1',
  };
  const startMutation = (
    settle: (callbacks: {
      onSuccess: (response: StartSimulationResponse) => void;
      onError: (error: Error) => void;
    }) => void
  ) =>
    ({
      mutate: vi.fn((_, callbacks) => settle(callbacks)),
    }) as unknown as ReturnType<typeof useStartSimulationMutation>;

  it('runs the saved revision and reports the start', async () => {
    const notify = vi.fn();
    const mutation = startMutation(({ onSuccess }) => onSuccess(started));

    await handleRunSimulation(notify, saved, mutation);

    expect(mutation.mutate).toHaveBeenCalledWith(
      { scenarioId: 'sc-1', request: { revision: 4 } },
      expect.any(Object)
    );
    expect(notify).toHaveBeenCalledWith('The simulation has started.');
    expect(useEditorStore.getState().simulationSession).toMatchObject({
      phase: 'running',
      runId: 'run-1',
      status: 'started',
    });
  });

  it('sends the CARLA OpenDRIVE of a map CARLA loads from another file', async () => {
    useEditorStore
      .getState()
      .updateSimConfigCarla({ map: 'strogino_modified_viewer' });
    mocks.carlaXodr.mockResolvedValue(VALID_XODR);
    const mutation = startMutation(({ onSuccess }) => onSuccess(started));

    await handleRunSimulation(vi.fn(), saved, mutation);

    expect(mocks.carlaXodr).toHaveBeenCalledWith('strogino_modified_viewer');
    expect(mutation.mutate).toHaveBeenCalledWith(
      { scenarioId: 'sc-1', request: { revision: 4, xodr: VALID_XODR } },
      expect.any(Object)
    );
  });

  it('reports a run that fails to start', async () => {
    const notify = vi.fn();
    const mutation = startMutation(({ onError }) =>
      onError(new Error('No free simulator.'))
    );

    await handleRunSimulation(notify, saved, mutation);

    await vi.waitFor(() =>
      expect(notify).toHaveBeenCalledWith('No free simulator.', 'error')
    );
    expect(useEditorStore.getState().simulationSession).toMatchObject({
      phase: 'error',
      error: 'No free simulator.',
    });
  });
});

describe('scenarioDraftCheck', () => {
  it('sends the map and scenario the editor holds', async () => {
    useEditorStore.getState().updateSimConfigCarla({ map: 'Town05' });
    useEditorStore.getState().addRSU(1, 2, 0);

    const check = await scenarioDraftCheck({ x: 3, y: 4 });

    expect(check).not.toHaveProperty('xodr');
    expect(check.map).toBe('Town05');
    expect(check.scenario.map_offsets).toEqual({ x: 3, y: 4 });
    expect(check.scenario.scenario_text).toContainEqual(
      expect.objectContaining({ vehicle: 'RSU' })
    );
  });

  it('sends the CARLA OpenDRIVE of a map CARLA loads from another file', async () => {
    useEditorStore
      .getState()
      .updateSimConfigCarla({ map: 'strogino_modified_viewer' });
    mocks.carlaXodr.mockResolvedValue(VALID_XODR);

    const check = await scenarioDraftCheck(null);

    expect(check).toMatchObject({
      map: 'strogino_modified_viewer',
      xodr: VALID_XODR,
    });
  });
});

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { mergeSimConfigWithDefaults } from '@scenario-export';
import { buildScenarioPayload } from './buildScenarioPayload';

const mocks = vi.hoisted(() => ({ capturePreview: vi.fn() }));

const storeState = {
  Scenario: {} as Record<string, unknown>,
  simConfig: undefined as unknown,
  sceneExplicitlyCleared: false,
  cars: [],
  points: [],
  lidars: [],
  RSUs: [],
  buildings: [],
  pedestrians: [],
};

vi.mock('@/store', () => ({
  useEditorStore: { getState: () => storeState },
}));

vi.mock(
  '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository',
  async (importOriginal) => ({
    ...(await importOriginal<
      typeof import('@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository')
    >()),
    getCachedXodrContent: () => 'cached-xodr-text',
  })
);

vi.mock('../utils/scenarioPreview', () => ({
  capturePreview: mocks.capturePreview,
}));

describe('buildScenarioPayload', () => {
  beforeEach(() => {
    storeState.Scenario = {
      id: 'sc-1',
      revision: 3,
      name: 'My Scenario',
      weather: 'ClearNoon',
      description: 'A test scenario',
    };
    storeState.simConfig = undefined;
    mocks.capturePreview.mockReturnValue('data:image/png;base64,PREVIEW');
  });

  it('sends the scenario, its map and a preview of the canvas', () => {
    const payload = buildScenarioPayload(null);

    expect(payload).toMatchObject({
      scenario_id: 'sc-1',
      revision: 3,
      name_of_scenario: 'My Scenario',
      description: 'A test scenario',
      map: 'Town10HD.xodr',
      file_: 'cached-xodr-text',
      explicit_clear: false,
      preview: 'data:image/png;base64,PREVIEW',
    });
  });

  it('uses the CARLA map when one is configured', () => {
    storeState.simConfig = { carla: { map: 'Town05' } };

    expect(buildScenarioPayload(null).map).toBe('Town05');
  });

  it('sends no id, name or description the scenario does not have', () => {
    storeState.Scenario = { id: '', name: '', description: '' };

    const payload = buildScenarioPayload(null);

    expect(payload.scenario_id).toBeNull();
    expect(payload.name_of_scenario).toBeNull();
    expect(payload.description).toBeNull();
  });

  it('sends the settings complete', () => {
    storeState.simConfig = { sim_duration: 42 };

    expect(buildScenarioPayload(null).scenario.settings).toEqual(
      mergeSimConfigWithDefaults({ sim_duration: 42 })
    );
  });
});

import { act, renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { defaultSimConfig } from '@scenario-export';
import { useEditorStore } from '@/store';
import { useStoreReset } from './useStoreReset';

describe('useStoreReset', () => {
  it('starts a new scenario from the default settings on the current map', () => {
    const store = useEditorStore.getState();
    store.updateScenario({ id: 'sc-1', revision: 3 });
    store.updateSimConfigCarla({ map: 'Town05', seed: 7 });
    store.updateSimConfig({ max_ticks: 50 });
    const { result } = renderHook(() => useStoreReset());

    act(() => result.current());

    const state = useEditorStore.getState();
    expect(state.Scenario).toMatchObject({ id: '', revision: undefined });
    expect(state.simConfig).toEqual({
      ...defaultSimConfig,
      carla: { ...defaultSimConfig.carla, map: 'Town05' },
    });
  });
});

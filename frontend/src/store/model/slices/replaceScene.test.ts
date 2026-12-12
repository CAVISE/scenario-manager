import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createHistoryTracker } from '@editor/hooks/createEvents/createHistoryTracker';
import { useEditorStore } from '@/store';

describe('replaceScene', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    useEditorStore.setState(useEditorStore.getInitialState(), true);
  });
  afterEach(() => vi.useRealTimers());

  it('loads objects with their ids without leaving an undo entry', () => {
    const state = useEditorStore.getState();
    const id = state.addCar(0, 0, 0, 'car', '00ff00');
    const dispose = createHistoryTracker({ getIsDragging: () => false });
    state.clearHistory();

    const stored = { ...useEditorStore.getState().cars[0], x: 99 };
    state.replaceScene({
      cars: [stored],
      points: [],
      lidars: [],
      RSUs: [],
      buildings: [],
      pedestrians: [],
    });
    vi.advanceTimersByTime(1000);
    dispose();

    expect(useEditorStore.getState().cars).toEqual([stored]);
    expect(useEditorStore.getState().cars[0].id).toBe(id);
    expect(useEditorStore.getState().historyStack).toEqual([]);
  });
});

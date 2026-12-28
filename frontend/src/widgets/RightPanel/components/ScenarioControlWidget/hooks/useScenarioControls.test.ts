import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { useEditorStore } from '@/store';
import { useScenarioControls } from './useScenarioControls';

const mocks = vi.hoisted(() => ({
  save: vi.fn(),
  deleteScenario: vi.fn(),
  run: vi.fn(),
  validate: vi.fn(),
  download: vi.fn(),
  mutation: { isPending: false },
}));

vi.mock('../Handlers', () => ({
  saveScenario: mocks.save,
  handleRunSimulation: mocks.run,
  scenarioDraftCheck: async (mapOffsets: unknown) => ({
    map: 'Town05',
    mapOffsets,
  }),
}));
vi.mock('@/api/simulation', () => ({
  simulationApi: { validate: mocks.validate },
}));
vi.mock('@scenario-export', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@scenario-export')>()),
  downloadConfigs: mocks.download,
}));
vi.mock('@editor/context', () => ({
  useHooks: () => ({}),
  useEditorRefs: () => ({
    odrMapRef: { current: { x_offs: 100, y_offs: 200 } },
  }),
}));
vi.mock('@editor/hooks/useApiHooks/useScenarioQueries', () => ({
  useScenarioCreateMutation: () => mocks.mutation,
  useScenarioPatchMutation: () => mocks.mutation,
  useScenarioDeleteMutation: () => ({ mutateAsync: mocks.deleteScenario }),
}));
vi.mock('@editor/hooks/useApiHooks/useSimulationMutation', () => ({
  useStartSimulationMutation: () => mocks.mutation,
}));
vi.mock('@/shared/ui/AppToast', () => ({
  useNoticeWithToast: (setNotice: (value: string) => void) => setNotice,
}));
vi.mock('@/api/errors', () => ({
  getApiErrorMessage: (_error: unknown, fallback: string) =>
    Promise.resolve(fallback),
}));

describe('scenario run workflow', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mocks.mutation.isPending = false;
    useEditorStore.setState(useEditorStore.getInitialState(), true);
    useEditorStore
      .getState()
      .updateScenario({ id: 'draft-1', name: 'City center' });
    mocks.save.mockResolvedValue({ id: 'saved-id', revision: 1 });
    mocks.run.mockResolvedValue(undefined);
  });

  it('saves before running with the map offsets and runs what was saved', async () => {
    const { result } = renderHook(() => useScenarioControls());
    await act(() => result.current.run());
    expect(mocks.save).toHaveBeenCalledWith(
      expect.objectContaining({ mapOffsets: { x: 100, y: 200 } })
    );
    expect(mocks.run).toHaveBeenCalledWith(
      expect.any(Function),
      { id: 'saved-id', revision: 1 },
      mocks.mutation
    );
  });

  it('cancels the run if saving fails', async () => {
    mocks.save.mockResolvedValue(null);
    const { result } = renderHook(() => useScenarioControls());
    await act(() => result.current.run());
    expect(mocks.run).not.toHaveBeenCalled();
    expect(result.current.isBusy).toBe(false);
  });

  it('blocks duplicate actions throughout asynchronous saving', async () => {
    let finishSave!: () => void;
    mocks.save.mockReturnValue(
      new Promise((resolve) => {
        finishSave = () => resolve({ id: 'saved-id', revision: 1 });
      })
    );
    const { result } = renderHook(() => useScenarioControls());
    let run!: Promise<void>;
    act(() => {
      run = result.current.run();
    });
    expect(result.current.isBusy).toBe(true);
    await act(async () => {
      await result.current.run();
      await result.current.save();
      await result.current.remove();
    });
    expect(mocks.save).toHaveBeenCalledOnce();
    expect(mocks.deleteScenario).not.toHaveBeenCalled();
    await act(async () => {
      finishSave();
      await run;
    });
    expect(mocks.run).toHaveBeenCalledOnce();
  });

  it('reports preparation failures and allows retrying', async () => {
    mocks.run.mockRejectedValueOnce(new Error('Map unavailable'));
    const { result } = renderHook(() => useScenarioControls());
    await act(() => result.current.run());
    expect(result.current.notice).toBe('Failed to run scenario.');
    expect(result.current.isBusy).toBe(false);
    await act(() => result.current.run());
    expect(mocks.run).toHaveBeenCalledTimes(2);
  });

  it('checks the unsaved scenario without saving it, even during a run', async () => {
    useEditorStore.getState().updateSimulationSession({ phase: 'running' });
    mocks.validate.mockResolvedValue({ valid: false, issues: [] });
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.validate());

    expect(mocks.save).not.toHaveBeenCalled();
    expect(mocks.validate).toHaveBeenCalledWith({
      map: 'Town05',
      mapOffsets: { x: 100, y: 200 },
    });
    expect(result.current.preflight).toEqual({ valid: false, issues: [] });
  });

  it('exports a saved scenario without unsaved changes as it is', async () => {
    useEditorStore.getState().updateScenario({ id: 'sc-1', revision: 7 });
    useEditorStore.getState().markScenarioClean();
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.exportConfigs('all'));

    expect(mocks.save).not.toHaveBeenCalled();
    expect(mocks.download).toHaveBeenCalledWith(
      { id: 'sc-1', revision: 7 },
      'all'
    );
  });

  it('exports nothing when saving fails', async () => {
    mocks.save.mockResolvedValue(null);
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.exportConfigs('all'));

    expect(mocks.download).not.toHaveBeenCalled();
  });

  it('says which generators an archive left out', async () => {
    mocks.download.mockResolvedValue(['sumo']);
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.exportConfigs('all'));

    expect(result.current.notice).toBe(
      'Not exported: sumo. See SKIPPED.txt in the archive.'
    );
  });

  it('does not save during a simulation to export changes', async () => {
    useEditorStore.getState().updateSimulationSession({ phase: 'running' });
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.exportConfigs('all'));

    expect(mocks.save).not.toHaveBeenCalled();
    expect(mocks.download).not.toHaveBeenCalled();
    expect(result.current.notice).toBe(
      'Save the scenario after the simulation finishes.'
    );
  });

  it('clears the previous check when a new one cannot run', async () => {
    mocks.validate.mockResolvedValue({ valid: true, issues: [] });
    const { result } = renderHook(() => useScenarioControls());
    await act(() => result.current.validate());

    mocks.validate.mockRejectedValue(new Error('gone'));
    await act(() => result.current.validate());

    expect(result.current.preflight).toBeNull();
  });

  it('prevents scene writes and another run while simulation is running', async () => {
    useEditorStore.getState().updateSimulationSession({ phase: 'running' });
    const { result } = renderHook(() => useScenarioControls());
    await act(async () => {
      await result.current.save();
      await result.current.remove();
      await result.current.run();
    });
    expect(mocks.save).not.toHaveBeenCalled();
    expect(mocks.deleteScenario).not.toHaveBeenCalled();
    expect(mocks.run).not.toHaveBeenCalled();
  });

  it('deletes the open scenario and says so', async () => {
    useEditorStore.getState().updateScenario({ id: ' sc-1 ' });
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.remove());

    expect(mocks.deleteScenario).toHaveBeenCalledWith({ id: 'sc-1' });
    expect(result.current.notice).toBe('The scenario has been deleted.');
  });

  it('deletes nothing without a scenario id', async () => {
    useEditorStore.getState().updateScenario({ id: '' });
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.remove());

    expect(mocks.deleteScenario).not.toHaveBeenCalled();
  });

  it('reports a failed delete', async () => {
    useEditorStore.getState().updateScenario({ id: 'sc-1' });
    mocks.deleteScenario.mockRejectedValue(new Error('gone'));
    const { result } = renderHook(() => useScenarioControls());

    await act(() => result.current.remove());

    expect(result.current.notice).toBe('Failed to delete scenario.');
  });
});

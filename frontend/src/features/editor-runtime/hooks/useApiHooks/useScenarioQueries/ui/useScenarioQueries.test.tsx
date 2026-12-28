import { scenarioContent } from '@/api/tests/scenarioContentFixture';
import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  scenarioKeys,
  useScenarioCreateMutation,
  useScenarioPatchMutation,
  useScenarioDeleteMutation,
  useScenariosListQuery,
} from './useScenarioQueries';

const listAllMock = vi.fn();
const createMock = vi.fn();
const updateMock = vi.fn();
const removeMock = vi.fn();
const updateScenarioMock = vi.fn();

vi.mock('@/api/scenarios', () => ({
  scenariosApi: {
    listAll: (...args: unknown[]) => listAllMock(...args),
    create: (...args: unknown[]) => createMock(...args),
    update: (...args: unknown[]) => updateMock(...args),
    remove: (...args: unknown[]) => removeMock(...args),
  },
}));

// The scenario open in the editor; mutations of others leave the editor alone.
const openScenario = { id: '' };

vi.mock('@/store', () => ({
  useEditorStore: Object.assign(
    (selector: (s: { updateScenario: typeof updateScenarioMock }) => unknown) =>
      selector({ updateScenario: updateScenarioMock }),
    { getState: () => ({ Scenario: openScenario }) }
  ),
}));

describe('useScenarioQueries', () => {
  beforeEach(() => {
    listAllMock.mockReset();
    createMock.mockReset();
    updateMock.mockReset();
    removeMock.mockReset();
    updateScenarioMock.mockReset();
    openScenario.id = '';
  });

  const makeWrapper = (client: QueryClient) =>
    function Wrapper({ children }: { children: React.ReactNode }) {
      return (
        <QueryClientProvider client={client}>{children}</QueryClientProvider>
      );
    };

  it('leaves the editor alone when another scenario is patched or deleted', async () => {
    openScenario.id = 'open-1';
    updateMock.mockResolvedValue({ status: 'success', revision: 9 });
    removeMock.mockResolvedValue({ status: 'success' });
    const client = new QueryClient();
    const patch = renderHook(() => useScenarioPatchMutation(), {
      wrapper: makeWrapper(client),
    });
    const remove = renderHook(() => useScenarioDeleteMutation(), {
      wrapper: makeWrapper(client),
    });

    await patch.result.current.mutateAsync({
      id: 'other-1',
      payload: { description: 'note' },
    });
    await remove.result.current.mutateAsync({ id: 'other-1' });

    expect(updateScenarioMock).not.toHaveBeenCalled();
  });

  it("leaves the editor's own save to update the editor", async () => {
    openScenario.id = 'open-1';
    updateMock.mockResolvedValue({ status: 'success', revision: 4 });
    const { result } = renderHook(() => useScenarioPatchMutation(), {
      wrapper: makeWrapper(new QueryClient()),
    });

    await result.current.mutateAsync({
      id: 'open-1',
      payload: { name_of_scenario: 'Sent', scenario: scenarioContent() },
    });

    expect(updateScenarioMock).not.toHaveBeenCalled();
  });

  it('invalidates scenario queries after create when payload has scenario_id', async () => {
    createMock.mockResolvedValue({ status: 'success', message: 'created' });
    const queryClient = new QueryClient();
    const invalidateQueries = vi.spyOn(queryClient, 'invalidateQueries');

    const { result } = renderHook(() => useScenarioCreateMutation(), {
      wrapper: makeWrapper(queryClient),
    });

    await result.current.mutateAsync({
      payload: {
        scenario_id: 'new-id',
        name_of_scenario: 'New',
        description: null,
        scenario: scenarioContent(),
        file_: null,
      },
      scenarioIdInput: 'new-id',
    });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.detail('new-id'),
    });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.list(),
    });
  });

  it('does not invalidate queries when create payload has no scenario_id', async () => {
    createMock.mockResolvedValue({ status: 'success', message: 'created' });
    const queryClient = new QueryClient();
    const invalidateQueries = vi.spyOn(queryClient, 'invalidateQueries');
    const { result } = renderHook(() => useScenarioCreateMutation(), {
      wrapper: makeWrapper(queryClient),
    });
    await result.current.mutateAsync({
      payload: {
        scenario_id: null,
        name_of_scenario: 'New',
        description: null,
        scenario: scenarioContent(),
        file_: null,
      },
    });
    expect(invalidateQueries).not.toHaveBeenCalled();
  });

  it('invalidates detail cache after patch using mutation id', async () => {
    updateMock.mockResolvedValue({ status: 'success', message: 'updated' });
    const queryClient = new QueryClient();
    const invalidateQueries = vi.spyOn(queryClient, 'invalidateQueries');
    const { result } = renderHook(() => useScenarioPatchMutation(), {
      wrapper: makeWrapper(queryClient),
    });
    openScenario.id = 's-x';
    await result.current.mutateAsync({ id: 's-x', payload: {} });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.detail('s-x'),
    });
  });

  it('useScenariosListQuery does not fetch when disabled', async () => {
    const queryClient = new QueryClient();
    const { result } = renderHook(() => useScenariosListQuery(false), {
      wrapper: makeWrapper(queryClient),
    });
    expect(result.current.fetchStatus).toBe('idle');
    expect(listAllMock).not.toHaveBeenCalled();
  });

  it('takes a description edited in the scenario list and its revision', async () => {
    updateMock.mockResolvedValue({ status: 'success', revision: 5 });
    const queryClient = new QueryClient();

    const { result } = renderHook(() => useScenarioPatchMutation(), {
      wrapper: makeWrapper(queryClient),
    });

    openScenario.id = 's-2';
    await result.current.mutateAsync({
      id: 's-2',
      payload: { description: 'Updated note' },
    });
    expect(updateScenarioMock).toHaveBeenCalledWith({
      description: 'Updated note',
      revision: 5,
    });
  });

  it('useScenarioDeleteMutation removes cached scenario and invalidates the list on success', async () => {
    removeMock.mockResolvedValue({ status: 'success', message: 'deleted' });
    const queryClient = new QueryClient();
    const removeQueries = vi.spyOn(queryClient, 'removeQueries');
    const invalidateQueries = vi.spyOn(queryClient, 'invalidateQueries');
    const { result } = renderHook(() => useScenarioDeleteMutation(), {
      wrapper: makeWrapper(queryClient),
    });
    openScenario.id = 'put-1';
    await result.current.mutateAsync({ id: 'put-1' });
    expect(removeQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.detail('put-1'),
    });
    expect(invalidateQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.list(),
    });
  });

  it('useScenarioDeleteMutation removes cache entry by mutation id', async () => {
    removeMock.mockResolvedValue({ status: 'success', message: 'deleted' });
    const queryClient = new QueryClient();
    const removeQueries = vi.spyOn(queryClient, 'removeQueries');
    const { result } = renderHook(() => useScenarioDeleteMutation(), {
      wrapper: makeWrapper(queryClient),
    });
    openScenario.id = 'put-x';
    await result.current.mutateAsync({ id: 'put-x' });
    expect(removeQueries).toHaveBeenCalledWith({
      queryKey: scenarioKeys.detail('put-x'),
    });
  });

  it('useScenariosListQuery fetches when enabled', async () => {
    listAllMock.mockResolvedValue({ items: [{ id: '1' }] });
    const queryClient = new QueryClient();
    const { result } = renderHook(() => useScenariosListQuery(true), {
      wrapper: makeWrapper(queryClient),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual([{ id: '1' }]);
  });
});

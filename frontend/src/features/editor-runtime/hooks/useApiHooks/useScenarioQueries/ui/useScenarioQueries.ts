import { HTTPError } from 'ky';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { scenariosApi } from '@/api/scenarios';
import { useEditorStore } from '@/store';
import type {
  ScenarioCreateVariables,
  ScenarioDeleteVariables,
  ScenarioPatchVariables,
} from '../types/useScenarioQueriesTypes';

export const scenarioKeys = {
  all: ['scenarios'] as const,
  detail: (id: string) => ['scenarios', id] as const,
  list: () => ['scenarios', 'list'] as const,
  versions: (id: string) => ['scenarios', id, 'versions'] as const,
};

export function useScenariosListQuery(enabled: boolean) {
  return useQuery({
    queryKey: scenarioKeys.list(),
    queryFn: async () => {
      const res = await scenariosApi.listAll();
      return res.items;
    },
    enabled,
  });
}

export function useScenarioVersionsQuery(id: string, offset = 0) {
  return useQuery({
    queryKey: [...scenarioKeys.versions(id), offset],
    queryFn: () => scenariosApi.listVersions(id, offset),
    staleTime: 0,
    enabled: Boolean(id),
  });
}

export function useScenarioCreateMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ payload, scenarioIdInput = '' }: ScenarioCreateVariables) =>
      scenariosApi.create(payload, scenarioIdInput),
    onSuccess: (data, variables) => {
      const id =
        variables.scenarioIdInput?.trim() ||
        variables.payload?.scenario_id?.trim() ||
        (data as unknown as { scenario_id?: string })?.scenario_id?.trim();
      if (id) {
        queryClient.setQueryData(scenarioKeys.detail(id), data);
        queryClient.invalidateQueries({ queryKey: scenarioKeys.detail(id) });
        queryClient.invalidateQueries({ queryKey: scenarioKeys.list() });
      }
    },
  });
}

export function useScenarioPatchMutation() {
  const queryClient = useQueryClient();
  const updateScenario = useEditorStore((s) => s.updateScenario);

  return useMutation({
    mutationFn: ({ id, payload }: ScenarioPatchVariables) =>
      scenariosApi.update({
        ...payload,
        scenario_id: id,
      }),
    onError: (error, { id }) => {
      if (error instanceof HTTPError && error.response.status === 409) {
        void queryClient.invalidateQueries({
          queryKey: scenarioKeys.versions(id),
        });
      }
    },
    onSuccess: (data, { id, payload, syncEditor = true }) => {
      queryClient.invalidateQueries({ queryKey: scenarioKeys.detail(id) });
      // The editor follows only the scenario it has open, and its own saves
      // update it themselves, so edits typed meanwhile are not undone.
      if (
        !syncEditor ||
        useEditorStore.getState().Scenario.id !== id ||
        payload.source_version_number !== undefined ||
        payload.scenario !== undefined
      ) {
        return;
      }
      // What is left is the scenario list's description edit.
      updateScenario({
        ...(payload.description != null && {
          description: payload.description,
        }),
        ...(data.revision != null && { revision: data.revision }),
      });
    },
  });
}

export function useScenarioDeleteMutation() {
  const queryClient = useQueryClient();
  const updateScenario = useEditorStore((s) => s.updateScenario);
  return useMutation({
    mutationFn: ({ id }: ScenarioDeleteVariables) => scenariosApi.remove(id),
    onSuccess: (_data, { id }) => {
      queryClient.removeQueries({ queryKey: scenarioKeys.detail(id) });
      queryClient.invalidateQueries({ queryKey: scenarioKeys.list() });
      if (useEditorStore.getState().Scenario.id !== id) return;
      updateScenario({
        id: '',
        revision: undefined,
        name: '',
        weather: '',
        file_: null,
      });
    },
  });
}

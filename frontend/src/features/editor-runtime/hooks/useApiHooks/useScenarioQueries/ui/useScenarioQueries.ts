import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { HTTPError } from 'ky';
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

export function useScenarioDetailQuery(id: string | null) {
  const updateScenario = useEditorStore((s) => s.updateScenario);

  return useQuery({
    queryKey: id ? scenarioKeys.detail(id) : scenarioKeys.all,
    enabled: !!id,
    queryFn: async () => {
      if (!id) throw new Error('scenario id is required');
      const data = await scenariosApi.get(id);
      updateScenario({
        id: data.scenario_id ?? '',
        name: data.scenario_name ?? data.name_of_scenario ?? '',
        weather: data.weather ?? '',
        description: data.description ?? '',
        file_: data.file_ ?? null,
        revision: data.revision,
      });
      return data;
    },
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
      if (!syncEditor) return;
      const p = payload as Record<string, unknown>;

      const update: Record<string, unknown> = { id };
      const name = p.name_of_scenario ?? p.scenario_name ?? p.name;
      if (name !== undefined) update.name = name;
      if (p.description !== undefined) update.description = p.description;
      if (p.weather !== undefined) update.weather = p.weather;
      if (p.file_ !== undefined) update.file_ = p.file_;
      if (data.revision !== undefined) update.revision = data.revision;

      updateScenario(update as Parameters<typeof updateScenario>[0]);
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
      updateScenario({ id: '', name: '', weather: '', file_: null });
    },
  });
}

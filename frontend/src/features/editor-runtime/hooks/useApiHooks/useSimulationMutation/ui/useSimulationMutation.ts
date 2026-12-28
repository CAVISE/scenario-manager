import { useMutation } from '@tanstack/react-query';
import { simulationApi } from '@/api/simulation';
import type { SavedRunRequest } from '@/api/types/simulationTypes';

export function useStartSimulationMutation() {
  return useMutation({
    mutationFn: ({
      scenarioId,
      request,
    }: {
      scenarioId: string;
      request: SavedRunRequest;
    }) => simulationApi.run(scenarioId, request),
  });
}

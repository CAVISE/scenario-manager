import { getApiErrorMessage } from '@/api/errors';
import type { SavedRunRequest } from '@/api/types/simulationTypes';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import { fetchCarlaOnlyXodr } from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';
import { useEditorStore } from '@/store';
import type { SavedScenarioRevision } from '@/entities/scenario';
import type { Notify } from '@/shared/ui/AppToast';

/** What a run or a preflight of the saved revision sends to the backend. */
export const savedRunRequest = async (
  revision: number
): Promise<SavedRunRequest> => {
  const xodr = await fetchCarlaOnlyXodr(
    useEditorStore.getState().simConfig.carla.map
  );
  return xodr ? { revision, xodr } : { revision };
};

export const handleRunSimulation = async (
  notify: Notify,
  saved: SavedScenarioRevision,
  startMutation: ReturnType<typeof useStartSimulationMutation>
) => {
  const request = await savedRunRequest(saved.revision);
  const { simulationSession, updateSimulationSession } =
    useEditorStore.getState();
  if (simulationSession.phase !== 'running') {
    updateSimulationSession({
      phase: 'running',
      runId: null,
      status: 'running',
      error: null,
      startedAt: Date.now(),
      tick: 0,
      maxTicks: 0,
      partial: false,
    });
  }

  startMutation.mutate(
    { scenarioId: saved.id, request },
    {
      onSuccess: (response) => {
        if (response.status === 'queued') {
          notify(
            'The simulation is queued and will start after the active run.'
          );
          return;
        }
        updateSimulationSession({
          runId: response.run_id,
          status: response.status,
        });
        notify('The simulation has started.');
      },
      onError: async (err) => {
        console.error(err);
        const message = await getApiErrorMessage(
          err,
          'Failed to start simulation.'
        );
        updateSimulationSession({
          phase: 'error',
          status: 'error',
          error: message,
        });
        notify(message, 'error');
      },
    }
  );
};

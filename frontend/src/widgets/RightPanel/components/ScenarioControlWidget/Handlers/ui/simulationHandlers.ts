import { getApiErrorMessage } from '@/api/errors';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import { useEditorStore } from '@/store';
import type { SavedScenarioRevision } from '@/entities/scenario';
import type { Notify } from '@/shared/ui/AppToast';

export const handleRunSimulation = async (
  notify: Notify,
  saved: SavedScenarioRevision,
  startMutation: ReturnType<typeof useStartSimulationMutation>
) => {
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
    { scenarioId: saved.id, request: { revision: saved.revision } },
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

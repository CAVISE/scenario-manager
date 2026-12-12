import { getApiErrorMessage } from '@/api/errors';
import type {
  SavedRunRequest,
  ScenarioDraftCheck,
} from '@/api/types/simulationTypes';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import { fetchCarlaOnlyXodr } from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';
import { useEditorStore } from '@/store';
import type { SavedScenarioRevision } from '@/entities/scenario';
import type { MapOffsets } from '@/shared/types/coordinateTransformTypes';
import type { Notify } from '@/shared/ui/AppToast';
import { buildScenarioDraft } from './buildScenarioPayload';

/** The CARLA OpenDRIVE of the editor's map, if CARLA loads another file. */
const carlaOpenDrive = async (): Promise<{ xodr?: string }> => {
  const xodr = await fetchCarlaOnlyXodr(
    useEditorStore.getState().simConfig.carla.map
  );
  return xodr ? { xodr } : {};
};

/** What a run of the saved revision sends to the backend. */
const savedRunRequest = async (revision: number): Promise<SavedRunRequest> => ({
  revision,
  ...(await carlaOpenDrive()),
});

/** What a check of the editor's scenario sends; nothing is saved. */
export const scenarioDraftCheck = async (
  mapOffsets: MapOffsets | null
): Promise<ScenarioDraftCheck> => ({
  ...buildScenarioDraft(mapOffsets),
  ...(await carlaOpenDrive()),
});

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

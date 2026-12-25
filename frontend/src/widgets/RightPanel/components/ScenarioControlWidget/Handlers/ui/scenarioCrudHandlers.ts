import { getApiErrorMessage } from '@/api/errors';
import type { SavedScenarioRevision } from '@/entities/scenario';
import { getScenarioDraftFingerprint } from '@/shared/lib/scenarioDraftFingerprint';
import type { MapOffsets } from '@/shared/types/coordinateTransformTypes';
import type { Notify } from '@/shared/ui/AppToast';
import { useEditorStore } from '@/store';
import {
  useScenarioCreateMutation,
  useScenarioPatchMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';
import { buildScenarioPayload } from './buildScenarioPayload';

type SaveScenarioOptions = {
  notify: Notify;
  createMutation: ReturnType<typeof useScenarioCreateMutation>;
  patchMutation: ReturnType<typeof useScenarioPatchMutation>;
  mapOffsets: MapOffsets | null;
};

/**
 * Saves the editor's scenario: creates it until it has a revision, then
 * patches that revision. Returns what was saved, or null after saying why.
 */
export const saveScenario = async ({
  notify,
  createMutation,
  patchMutation,
  mapOffsets,
}: SaveScenarioOptions): Promise<SavedScenarioRevision | null> => {
  const state = useEditorStore.getState();
  const { id, revision } = state.Scenario;
  const created = !(id && revision);
  // Edits made while the request runs stay unsaved.
  const sent = getScenarioDraftFingerprint(state);
  try {
    const payload = buildScenarioPayload(mapOffsets);
    const response = created
      ? await createMutation.mutateAsync({ payload, scenarioIdInput: id })
      : await patchMutation.mutateAsync({ id, payload });
    if (!response.revision) {
      throw new Error('The server did not return the saved revision.');
    }
    const saved = {
      id: response.scenario_id?.trim() || id,
      revision: response.revision,
    };
    const store = useEditorStore.getState();
    store.updateScenario(saved);
    store.setSceneExplicitlyCleared(false);
    store.markScenarioClean(sent);
    const message = created
      ? 'Scenario saved.'
      : 'The scenario has been updated.';
    notify(response.warning ? `${message} ${response.warning}` : message);
    return saved;
  } catch (err) {
    console.error(err);
    notify(
      await getApiErrorMessage(err, 'Failed to save the scenario.'),
      'error'
    );
    return null;
  }
};

import { HTTPError } from 'ky';
import { getApiErrorMessage } from '@/api/errors';
import type { SavedScenarioRevision } from '@/entities/scenario';
import {
  getScenarioDraftFingerprint,
  hasUnsavedScenarioChanges,
} from '@/shared/lib/scenarioDraftFingerprint';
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
  asBranch?: boolean;
  onRevisionConflict?: (version: SavedScenarioRevision) => void;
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
  asBranch = false,
  onRevisionConflict,
}: SaveScenarioOptions): Promise<SavedScenarioRevision | null> => {
  const state = useEditorStore.getState();
  const { id, revision, latestRevision } = state.Scenario;
  const created = !(id && revision);
  // Edits made while the request runs stay unsaved.
  if (asBranch && created) return null;
  const historical =
    latestRevision !== undefined && latestRevision > (revision ?? 0);
  const sent = getScenarioDraftFingerprint(state);
  try {
    const priorMetadata = state.savedScenarioFingerprint
      ? (JSON.parse(state.savedScenarioFingerprint).scenario as Pick<
          typeof state.Scenario,
          'name' | 'description'
        >)
      : undefined;
    const payload = buildScenarioPayload(mapOffsets);
    const response = created
      ? await createMutation.mutateAsync({ payload, scenarioIdInput: id })
      : await patchMutation.mutateAsync({
          id,
          payload: {
            ...(historical && !asBranch && !hasUnsavedScenarioChanges(state)
              ? {}
              : payload),
            revision: asBranch ? undefined : (latestRevision ?? revision),
            source_version_number: revision,
            ...(asBranch ? { save_as_branch: true } : {}),
            name_of_scenario:
              asBranch || priorMetadata?.name === state.Scenario.name
                ? undefined
                : payload.name_of_scenario,
            description:
              asBranch ||
              priorMetadata?.description === state.Scenario.description
                ? undefined
                : payload.description,
          },
        });
    if (!response.revision) {
      throw new Error('The server did not return the saved revision.');
    }
    const saved = {
      id: response.scenario_id?.trim() || id,
      revision: response.revision,
    };
    const store = useEditorStore.getState();
    store.updateScenario({ ...saved, latestRevision: undefined });
    store.setSceneExplicitlyCleared(false);
    if (!asBranch || priorMetadata) {
      store.markScenarioClean(
        asBranch && priorMetadata
          ? getScenarioDraftFingerprint({
              ...state,
              Scenario: {
                ...state.Scenario,
                name: priorMetadata.name,
                description: priorMetadata.description,
              },
            })
          : sent
      );
    }
    const message = created
      ? 'Scenario saved.'
      : asBranch
        ? `Saved scene as version ${saved.revision}. Any edits to the shared name or description remain unsaved.`
        : 'The scenario has been updated.';
    notify(response.warning ? `${message} ${response.warning}` : message);
    return saved;
  } catch (err) {
    console.error(err);
    const message = await getApiErrorMessage(
      err,
      'Failed to save the scenario.'
    );
    const conflict = err instanceof HTTPError && err.response.status === 409;
    if (
      conflict &&
      message ===
        'Scenario was changed in another session; reload before saving' &&
      id &&
      revision
    ) {
      onRevisionConflict?.({ id, revision });
    }
    notify(
      conflict ? `${message} Your changes are still in the editor.` : message,
      'error'
    );
    return null;
  }
};

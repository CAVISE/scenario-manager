import {
  validateDeletePayload,
  validateUpdatePayload,
} from '@/api/scenarioValidation';
import { getApiErrorMessage } from '@/api/errors';
import { useEditorStore } from '@/store';
import {
  useScenarioCreateMutation,
  useScenarioDeleteMutation,
  useScenarioPatchMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';

import { buildScenarioPayload } from './scenario.load.handler';
import type { SetNotice } from '../types/scenario.load.handlerTypes';

export const handleCreate = async (
  setNotice: SetNotice,
  createMutation: ReturnType<typeof useScenarioCreateMutation>
): Promise<boolean> => {
  try {
    const payload = buildScenarioPayload();
    const scenarioName = payload.name_of_scenario ?? payload.scenario_name;
    if (!scenarioName || !scenarioName.trim()) {
      setNotice('Scenario name is required.', 'warning');
      return false;
    }

    const data = await createMutation.mutateAsync({
      payload,
      scenarioIdInput: payload.scenario_id ?? '',
    });
    const resolvedId = data?.scenario_id?.trim() || '';

    if (resolvedId) {
      useEditorStore.getState().updateScenario({
        id: resolvedId,
        revision: data.revision ?? undefined,
      });
    }
    useEditorStore.getState().setSceneExplicitlyCleared(false);
    useEditorStore.getState().markScenarioClean?.();
    setNotice('Scenario saved.', 'success');
    return true;
  } catch (err) {
    console.error(err);
    setNotice(
      await getApiErrorMessage(err, 'Failed to save scenario.'),
      'error'
    );
    return false;
  }
};

export const handlePatch = async (
  setNotice: SetNotice,
  scenarioIdInput: string,
  hasId: boolean,
  patchMutation: ReturnType<typeof useScenarioPatchMutation>
): Promise<boolean> => {
  if (!hasId) return false;
  try {
    const id = scenarioIdInput.trim();
    const payload = buildScenarioPayload();
    const validation = validateUpdatePayload(id, payload);
    if (!validation.ok) {
      setNotice(validation.message, 'warning');
      return false;
    }
    const result = await patchMutation.mutateAsync({ id, payload });
    if (result?.revision) {
      useEditorStore.getState().updateScenario({ revision: result.revision });
    }
    useEditorStore.getState().setSceneExplicitlyCleared(false);
    useEditorStore.getState().markScenarioClean?.();
    setNotice(
      result?.warning
        ? `The scenario has been updated. ${result.warning}`
        : 'The scenario has been updated.',
      result?.warning ? 'warning' : 'success'
    );
    return true;
  } catch (err) {
    console.error(err);
    setNotice(
      await getApiErrorMessage(err, 'Failed to update the scenario.'),
      'error'
    );
    return false;
  }
};

export const handleDelete = async (
  setNotice: SetNotice,
  scenarioIdInput: string,
  hasId: boolean,
  deleteMutation: ReturnType<typeof useScenarioDeleteMutation>
) => {
  if (!hasId) return;
  try {
    const id = scenarioIdInput.trim();
    const validation = validateDeletePayload(id);
    if (!validation.ok) {
      setNotice(validation.message, 'warning');
      return;
    }
    await deleteMutation.mutateAsync({ id, payload: buildScenarioPayload() });
    setNotice('The scenario has been deleted.', 'success');
  } catch (err) {
    console.error(err);
    setNotice(
      await getApiErrorMessage(err, 'Failed to delete scenario.'),
      'error'
    );
  }
};

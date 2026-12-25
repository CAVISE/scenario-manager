import { useRef, useState } from 'react';
import { getApiErrorMessage } from '@/api/errors';
import { simulationApi } from '@/api/simulation';
import type { ScenarioPreflightResult } from '@/api/types/simulationTypes';
import type { SavedScenarioRevision } from '@/entities/scenario';
import { downloadConfigs, type ConfigExportTarget } from '@scenario-export';
import { hasUnsavedScenarioChanges } from '@/shared/lib/scenarioDraftFingerprint';
import { useNoticeWithToast } from '@/shared/ui/AppToast';
import { useEditorStore } from '@/store';
import { useEditorRefs } from '@editor/context';
import { getOdrMapOffsets } from '@editor/lib/getOdrMapOffsets';
import {
  useScenarioCreateMutation,
  useScenarioDeleteMutation,
  useScenarioPatchMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import {
  handleRunSimulation,
  saveScenario,
  scenarioDraftCheck,
} from '../Handlers';
import type {
  ScenarioControls,
  ScenarioOperation,
} from '../types/ScenarioControlWidgetTypes';

export function useScenarioControls(): ScenarioControls {
  const { odrMapRef } = useEditorRefs();
  const createMutation = useScenarioCreateMutation();
  const patchMutation = useScenarioPatchMutation();
  const deleteMutation = useScenarioDeleteMutation();
  const startMutation = useStartSimulationMutation();
  const [operation, setOperation] = useState<ScenarioOperation | null>(null);
  const operationRef = useRef<ScenarioOperation | null>(null);
  const [notice, setNotice] = useState('');
  const [preflight, setPreflight] = useState<ScenarioPreflightResult | null>(
    null
  );
  const notify = useNoticeWithToast(setNotice);

  const mapOffsets = () => getOdrMapOffsets(odrMapRef.current);

  const saveCurrent = () =>
    saveScenario({
      notify,
      createMutation,
      patchMutation,
      mapOffsets: mapOffsets(),
    });

  /** The backend builds configs from a saved revision, so save first if
   * the editor holds changes; null when saving failed (already reported). */
  const ensureSaved = async (): Promise<SavedScenarioRevision | null> => {
    const state = useEditorStore.getState();
    const { id, revision } = state.Scenario;
    if (id && revision && !hasUnsavedScenarioChanges(state)) {
      return { id, revision };
    }
    if (state.simulationSession.phase === 'running') {
      notify('Save the scenario after the simulation finishes.', 'error');
      return null;
    }
    return saveCurrent();
  };

  const execute = async (
    next: ScenarioOperation,
    task: () => Promise<unknown>
  ) => {
    const { isMapLoading, simulationSession } = useEditorStore.getState();
    if (
      operationRef.current ||
      startMutation.isPending ||
      isMapLoading ||
      (next !== 'validate' &&
        next !== 'export' &&
        simulationSession.phase === 'running')
    )
      return;

    operationRef.current = next;
    setOperation(next);
    setNotice('');
    try {
      await task();
    } catch (error) {
      notify(
        await getApiErrorMessage(error, `Failed to ${next} scenario.`),
        'error'
      );
    } finally {
      operationRef.current = null;
      setOperation(null);
    }
  };

  /** Checks what the editor holds, so the user sees what to fix before
   * deciding to save. */
  const validate = async () => {
    setPreflight(null);
    setPreflight(
      await simulationApi.validate(await scenarioDraftCheck(mapOffsets()))
    );
  };

  const run = async () => {
    const saved = await ensureSaved();
    if (saved) await handleRunSimulation(notify, saved, startMutation);
  };

  const exportConfigs = async (target: ConfigExportTarget) => {
    const saved = await ensureSaved();
    if (!saved) return;
    const skipped = await downloadConfigs(saved, target);
    if (skipped.length) {
      notify(
        `Not exported: ${skipped.join(', ')}. See SKIPPED.txt in the archive.`,
        'warning'
      );
    }
  };

  const remove = async () => {
    const id = useEditorStore.getState().Scenario.id.trim();
    if (!id) return;
    await deleteMutation.mutateAsync({ id });
    notify('The scenario has been deleted.');
  };

  return {
    notice,
    operation,
    isBusy: operation !== null || startMutation.isPending,
    preflight,
    save: () => execute('save', saveCurrent),
    remove: () => execute('delete', remove),
    run: () => execute('run', run),
    validate: () => execute('validate', validate),
    exportConfigs: (target) => execute('export', () => exportConfigs(target)),
  };
}

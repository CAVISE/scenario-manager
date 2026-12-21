import { useEffect, useRef, useState } from 'react';
import { getApiErrorMessage } from '@/api/errors';
import { simulationApi } from '@/api/simulation';
import type { ScenarioPreflightResult } from '@/api/types/simulationTypes';
import { useNoticeWithToast } from '@/shared/ui/AppToast';
import { useEditorStore } from '@/store';
import { hasUnsavedScenarioChanges } from '@/shared/lib/scenarioDraftFingerprint';
import { useEditorRefs, useHooks } from '@editor/context';
import { getOdrMapOffsets } from '@editor/lib/getOdrMapOffsets';
import { odrOffsetsToCarlaOffsets } from '@/shared/lib/coordinateTransform';
import {
  useScenarioCreateMutation,
  useScenarioDeleteMutation,
  useScenarioPatchMutation,
} from '@editor/hooks/useApiHooks/useScenarioQueries';
import { useStartSimulationMutation } from '@editor/hooks/useApiHooks/useSimulationMutation';
import {
  handleCreate,
  buildStartSimulationPayload,
  handleDelete,
  handleLoad,
  handlePatch,
  handleRunSimulation,
} from '../Handlers';
import type {
  ScenarioControls,
  ScenarioOperation,
} from '../types/ScenarioControlWidgetTypes';

export function useScenarioControls(): ScenarioControls {
  const { odrMapRef } = useEditorRefs();
  const { updateSceneGraph, loadFile, setStep } = useHooks();
  const createMutation = useScenarioCreateMutation();
  const patchMutation = useScenarioPatchMutation();
  const deleteMutation = useScenarioDeleteMutation();
  const startMutation = useStartSimulationMutation();
  const [operation, setOperation] = useState<ScenarioOperation | null>(null);
  const operationRef = useRef<ScenarioOperation | null>(null);
  const preflightRequestRef = useRef(0);
  const [notice, setNotice] = useState('');
  const [preflight, setPreflight] = useState<ScenarioPreflightResult | null>(
    null
  );
  const notify = useNoticeWithToast(setNotice);

  useEffect(
    () => () => {
      preflightRequestRef.current += 1;
    },
    []
  );

  const saveCurrent = () => {
    const id = useEditorStore.getState().Scenario.id.trim();
    return id
      ? handlePatch(notify, id, true, patchMutation)
      : handleCreate(notify, createMutation);
  };

  const execute = async (next: ScenarioOperation) => {
    if (
      operationRef.current ||
      startMutation.isPending ||
      useEditorStore.getState().isMapLoading ||
      (next !== 'validate' &&
        useEditorStore.getState().simulationSession.phase === 'running')
    )
      return;

    operationRef.current = next;
    setOperation(next);
    setNotice('');
    try {
      if (next === 'validate') {
        const requestId = ++preflightRequestRef.current;
        const mapOffsets = getOdrMapOffsets(odrMapRef.current);
        const payload = await buildStartSimulationPayload(
          useEditorStore.getState().Scenario.id,
          mapOffsets ? odrOffsetsToCarlaOffsets(mapOffsets) : undefined
        );
        const result = await simulationApi.preflight(payload);
        if (requestId === preflightRequestRef.current) setPreflight(result);
        return;
      }
      if (next === 'delete') {
        const id = useEditorStore.getState().Scenario.id.trim();
        await handleDelete(notify, id, Boolean(id), deleteMutation);
      } else {
        const saved = await saveCurrent();
        if (next !== 'run' || !saved) return;
        const id = useEditorStore.getState().Scenario.id;
        const mapOffsets = getOdrMapOffsets(odrMapRef.current);
        await handleRunSimulation(
          notify,
          id,
          startMutation,
          mapOffsets ? odrOffsetsToCarlaOffsets(mapOffsets) : undefined
        );
      }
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

  const openVersion = async (version: number | 'latest') => {
    const state = useEditorStore.getState();
    const id = state.Scenario.id.trim();
    if (
      !id ||
      operationRef.current ||
      startMutation.isPending ||
      state.isMapLoading ||
      state.simulationSession.phase === 'running'
    )
      return false;
    if (
      hasUnsavedScenarioChanges(state) &&
      !window.confirm('Discard unsaved changes and open a saved version?')
    )
      return false;

    operationRef.current = 'load';
    setOperation('load');
    setNotice('');
    try {
      return await handleLoad({
        hasId: true,
        scenarioIdInput: id,
        version,
        setNotice: notify,
        updateSceneGraph,
        loadFile,
        setStep,
        isCurrent: () => useEditorStore.getState().Scenario.id.trim() === id,
      });
    } finally {
      operationRef.current = null;
      setOperation(null);
    }
  };

  return {
    notice,
    openVersion,
    operation,
    isBusy: operation !== null || startMutation.isPending,
    preflight,
    save: () => execute('save'),
    remove: () => execute('delete'),
    run: () => execute('run'),
    validate: () => execute('validate'),
  };
}

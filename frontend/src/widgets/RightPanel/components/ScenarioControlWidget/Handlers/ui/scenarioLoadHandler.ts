import { getApiErrorMessage } from '@/api/errors';
import { queryClient } from '@/api/queryClient';
import { scenariosApi } from '@/api/scenarios';
import { defaultSimConfig, mergeSimConfigWithDefaults } from '@scenario-export';
import { fromScenarioContent } from '@/api/scenarioContent';
import { scenarioKeys } from '@editor/hooks/useApiHooks/useScenarioQueries';
import {
  fetchXodrText,
  getStoredXodrName,
  isOpenDrive,
  setStoredXodrName,
} from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';
import { useEditorStore } from '@/store';
import { useWorkspacePreferences } from '@/store/ui/useWorkspacePreferences';
import type { Car, Point } from '@/entities/vehicle';
import { getCarsNeedingRouteAlignment } from '@editor/hooks/useEditorScene/hooks/carFunctions/utils/routeOrientation';
import { toCarlaMapNameFromXodr } from '@/features/simulation-config';
import { beginMapLoadRequest } from '@editor/lib/mapLoadRequest';
import { flushPendingHistory } from '@editor/hooks/createEvents/createHistoryTracker/ui/createHistoryTracker';

import type { LoadScenarioOptions } from '../types/scenario.load.handlerTypes';

export const handleLoad = async ({
  hasId,
  scenarioIdInput,
  setNotice,
  updateSceneGraph,
  loadFile,
  setStep,
  isCurrent: isCallerCurrent,
  initializeMapWhenMissing = false,
}: LoadScenarioOptions) => {
  if (!hasId) return false;
  const isMapLoadCurrent = beginMapLoadRequest();
  const isCurrent = () => isMapLoadCurrent() && (isCallerCurrent?.() ?? true);
  setStep?.('map');
  try {
    const id = scenarioIdInput.trim();
    const data = await queryClient.fetchQuery({
      queryKey: scenarioKeys.detail(id),
      queryFn: () => scenariosApi.get(id),
    });
    if (!isCurrent()) return false;
    const xodr = data.file_;
    const fallbackMapName = initializeMapWhenMissing
      ? getStoredXodrName(useEditorStore.getState().simConfig?.carla?.map)
      : null;
    const map =
      data.map ||
      (xodr && !isOpenDrive(xodr) ? toCarlaMapNameFromXodr(xodr) : null) ||
      fallbackMapName;
    const mapSource = xodr ?? fallbackMapName;
    if (mapSource) {
      const text = isOpenDrive(mapSource)
        ? mapSource
        : await fetchXodrText(mapSource);
      if (!isCurrent()) return false;
      const loaded = await loadFile(
        text,
        true,
        isOpenDrive(mapSource) ? undefined : mapSource
      );
      if (loaded === false) throw new Error('Failed to load the scenario map.');
    }
    if (!isCurrent()) return false;

    // The map column is the scenario's map; the copy in settings is ignored.
    const settings = mergeSimConfigWithDefaults(data.content.settings);
    useEditorStore.setState({
      simConfig: {
        ...settings,
        carla: { ...settings.carla, map: map || defaultSimConfig.carla.map },
      },
    });
    if (map) setStoredXodrName(map);
    const state = useEditorStore.getState();
    state.updateScenario({
      id: data.scenario_id ?? '',
      name: data.name_of_scenario ?? '',
      weather: '',
      description: data.description ?? '',
      file_: data.file_ ?? null,
      revision: data.revision,
    });

    // Edits not yet in the history would land after it is cleared.
    flushPendingHistory();
    state.replaceScene(fromScenarioContent(data.content));
    alignLoadedCarsToRoutes();

    state.clearHistory();
    state.clearDeletionHistory();
    state.markScenarioClean();
    updateSceneGraph();
    setNotice('The scenario has been uploaded.');
    if (!xodr) setStep?.('done');
    return true;
  } catch (err) {
    if (!isCurrent()) return false;
    console.error(err);
    setStep?.('done');
    if (
      err instanceof Error &&
      err.message.includes('Failed to render buildings')
    ) {
      console.error('[handleLoad] Building rendering error:', err);
    } else {
      setNotice(await getApiErrorMessage(err, 'Failed to load scenario.'));
    }
    return false;
  }
};

function alignLoadedCarsToRoutes() {
  if (!useWorkspacePreferences.getState().alignVehiclesToRoute) return;

  const state = useEditorStore.getState();
  getCarsNeedingRouteAlignment(
    state.cars as Car[],
    state.points as Point[]
  ).forEach(({ id, rotation }) => state.updateCar(id, { rotation }));
}

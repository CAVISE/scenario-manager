import { useEditorStore } from '@/store';
import type { ScenarioPayload } from '@/api/types/IScenarioTypes';
import type { ScenarioDraft } from '@/api/types/simulationTypes';
import { toScenarioContent } from '@/api/scenarioContent';
import { mergeSimConfigWithDefaults } from '@scenario-export';
import type { MapOffsets } from '@/shared/types/coordinateTransformTypes';
import {
  DEFAULT_XODR,
  getCachedXodrContent,
} from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';
import { capturePreview } from '../utils/scenarioPreview';

/** The editor's map and scenario, unsaved changes included. */
export function buildScenarioDraft(
  mapOffsets: MapOffsets | null
): ScenarioDraft {
  const s = useEditorStore.getState();

  return {
    map: s.simConfig?.carla?.map || DEFAULT_XODR,
    // The backend stores the settings as sent, so they go complete.
    scenario: toScenarioContent(
      { ...s, simConfig: mergeSimConfigWithDefaults(s.simConfig) },
      mapOffsets
    ),
  };
}

export function buildScenarioPayload(
  mapOffsets: MapOffsets | null
): ScenarioPayload {
  const s = useEditorStore.getState();

  return {
    ...buildScenarioDraft(mapOffsets),
    scenario_id: s.Scenario?.id || null,
    revision: s.Scenario?.revision,
    explicit_clear: s.sceneExplicitlyCleared,
    name_of_scenario: s.Scenario?.name || null,
    description: s.Scenario?.description || null,
    preview: capturePreview(),
    file_: getCachedXodrContent(),
  };
}

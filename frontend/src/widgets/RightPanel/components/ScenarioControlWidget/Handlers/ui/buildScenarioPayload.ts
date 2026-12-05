import { useEditorStore } from '@/store';
import type { ScenarioPayload } from '@/api/types/IScenarioTypes';
import { toScenarioContent } from '@/api/scenarioContent';
import { mergeSimConfigWithDefaults } from '@scenario-export';
import type { MapOffsets } from '@/shared/types/coordinateTransformTypes';
import {
  DEFAULT_XODR,
  getCachedXodrContent,
} from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';
import { capturePreview } from '../utils/scenarioPreview';

export function buildScenarioPayload(
  mapOffsets: MapOffsets | null
): ScenarioPayload {
  const s = useEditorStore.getState();

  return {
    scenario_id: s.Scenario?.id || null,
    revision: s.Scenario?.revision,
    map: s.simConfig?.carla?.map || DEFAULT_XODR,
    explicit_clear: s.sceneExplicitlyCleared,
    name_of_scenario: s.Scenario?.name || null,
    description: s.Scenario?.description || null,
    preview: capturePreview(),
    file_: getCachedXodrContent(),
    // The backend stores the settings as sent, so they go complete.
    scenario: toScenarioContent(
      { ...s, simConfig: mergeSimConfigWithDefaults(s.simConfig) },
      mapOffsets
    ),
  };
}

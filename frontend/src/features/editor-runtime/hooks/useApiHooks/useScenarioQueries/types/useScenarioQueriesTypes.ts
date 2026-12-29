import type { ScenarioPayload } from '@/api/types/IScenarioTypes';

export interface ScenarioCreateVariables {
  payload: ScenarioPayload;
  scenarioIdInput?: string;
}

export interface ScenarioPatchVariables {
  id: string;
  payload: Partial<ScenarioPayload>;
  syncEditor?: boolean;
}

export interface ScenarioDeleteVariables {
  id: string;
}

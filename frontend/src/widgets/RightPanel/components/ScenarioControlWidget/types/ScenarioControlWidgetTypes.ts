import type { ScenarioPreflightResult } from '@/api/types/simulationTypes';
import type { ConfigExportTarget } from '@scenario-export';

export type ScenarioOperation =
  'save' | 'delete' | 'run' | 'validate' | 'export' | 'load';

export interface ScenarioControls {
  notice: string;
  saveConflictedDraft?: () => Promise<void>;
  openVersion: (version: number | 'latest') => Promise<boolean>;
  operation: ScenarioOperation | null;
  isBusy: boolean;
  preflight: ScenarioPreflightResult | null;
  save: () => Promise<void>;
  remove: () => Promise<void>;
  run: () => Promise<void>;
  validate: () => Promise<void>;
  exportConfigs: (target: ConfigExportTarget) => Promise<void>;
}

export interface ScenarioControlWidgetProps {
  controls: ScenarioControls;
  readOnly?: boolean;
  onOpenSimulation: () => void;
  onOpenResults: () => void;
  onOpenSettings: () => void;
}

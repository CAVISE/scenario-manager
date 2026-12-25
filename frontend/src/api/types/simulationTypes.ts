import type { ScenarioContent } from '../scenarioContent';

export interface ScenarioPreflightIssue {
  code: string;
  message: string;
  path: Array<string | number>;
  severity: 'error' | 'warning';
  entity_id: string | null;
}

export interface ScenarioPreflightResult {
  valid: boolean;
  issues: ScenarioPreflightIssue[];
}

interface CarlaOpenDrive {
  /** CARLA OpenDRIVE of a map whose CARLA file differs from the editor's. */
  xodr?: string;
}

export interface SavedRunRequest extends CarlaOpenDrive {
  /** The revision the user saw; the backend refuses any other with 409. */
  revision: number;
}

/** The editor's map and scenario as a save would send them. */
export interface ScenarioDraft {
  map: string;
  scenario: ScenarioContent;
}

/** A check of the editor's scenario, unsaved changes included; the backend
 * stores nothing. */
export interface ScenarioDraftCheck extends ScenarioDraft, CarlaOpenDrive {}

export interface StartSimulationResponse {
  status: 'started' | 'queued';
  map: string;
  run_id: string;
}

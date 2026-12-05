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

export interface SavedRunRequest {
  /** The revision the user saw; the backend refuses any other with 409. */
  revision: number;
  /** CARLA OpenDRIVE of a map whose CARLA file differs from the editor's. */
  xodr?: string;
}

export interface StartSimulationResponse {
  status: 'started' | 'queued';
  map: string;
  run_id: string;
}

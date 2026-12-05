import type { ScenarioContent } from '../scenarioContent';
import type { ScenarioPreflightIssue } from './simulationTypes';

export interface ScenarioPayload {
  scenario_id: string | null;
  name_of_scenario: string | null;
  description?: string | null;
  preview?: string | null;
  scenario: ScenarioContent;
  file_: string | null;
  map?: string | null;
  explicit_clear?: boolean;
  revision?: number;
}

export interface ScenarioDetail {
  scenario_id: string;
  revision?: number;
  name_of_scenario: string | null;
  description?: string | null;
  preview?: string | null;
  file_?: string | null;
  map?: string | null;
  content: ScenarioContent;
}

export interface ScenarioListItem {
  id: number;
  scenario_id: string;
  name: string;
  preview: string | null;
  annotation: string | null;
}

export interface ScenarioPageResponse {
  items: ScenarioListItem[];
  total: number;
  offset: number;
  limit: number;
}

export interface ScenarioMutationResponse {
  status: string;
  message: string;
  scenario_id?: string | null;
  revision?: number | null;
  warning?: string | null;
}

export interface ScenarioApiDetail {
  id: number;
  scenario_id: string;
  revision: number;
  name_of_scenario: string | null;
  /** The scenario in the current storage format, upgraded by the backend. */
  content: ScenarioContent;
  preview?: string | null;
  annotation?: string | null;
  file_?: string | null;
  map?: string | null;
}

export type ValidationResult = { ok: true } | { ok: false; message: string };

export type ValidationIssue = {
  msg?: string;
  loc?: (string | number)[];
};

export type ApiErrorDetail =
  | string
  | ValidationIssue[]
  | { issues?: Pick<ScenarioPreflightIssue, 'message'>[] }
  | undefined;

export type ApiErrorPayload =
  | {
      detail?: ApiErrorDetail;
      message?: string;
      error?: string;
    }
  | string
  | null
  | undefined;

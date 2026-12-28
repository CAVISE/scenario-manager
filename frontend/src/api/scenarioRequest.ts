import type {
  ScenarioApiDetail,
  ScenarioDetail,
  ScenarioPayload,
} from './types/IScenarioTypes';
import {
  validateUpdatePayload,
  validateUploadPayload,
} from './scenarioValidation';

export function toUploadScenarioBody(
  payload: ScenarioPayload,
  scenarioIdInput = ''
) {
  const validation = validateUploadPayload(payload, scenarioIdInput);
  if (!validation.ok) {
    throw new Error(validation.message);
  }

  const name = payload.name_of_scenario?.trim() ?? '';
  return {
    scenario_id:
      scenarioIdInput.trim() || payload.scenario_id?.trim() || undefined,
    name_of_scenario: name,
    description: payload.description ?? undefined,
    preview: payload.preview ?? undefined,
    file_: payload.file_ ?? undefined,
    scenario: payload.scenario,
    ...(payload.map ? { map: payload.map } : {}),
  };
}

export function toUpdateScenarioBody(
  payload: Partial<ScenarioPayload> & { scenario_id: string }
) {
  const validation = validateUpdatePayload(payload.scenario_id, payload);
  if (!validation.ok) {
    throw new Error(validation.message);
  }

  return {
    scenario_id: payload.scenario_id,
    ...(payload.revision ? { expected_revision: payload.revision } : {}),
    ...(payload.source_version_number
      ? { source_version_number: payload.source_version_number }
      : {}),
    ...(payload.save_as_branch ? { save_as_branch: true } : {}),
    scenario_name: payload.name_of_scenario ?? undefined,
    annotation: payload.description ?? undefined,
    ...(payload.preview === undefined ? {} : { preview: payload.preview }),
    file_: payload.file_ ?? undefined,
    ...(payload.scenario !== undefined ? { scenario: payload.scenario } : {}),
    map: payload.map ?? undefined,
    explicit_clear: payload.explicit_clear ?? false,
  };
}

export function normalizeLoadedScenario(
  row: ScenarioApiDetail
): ScenarioDetail {
  return {
    scenario_id: row.scenario_id,
    revision: row.revision,
    name_of_scenario: row.name_of_scenario,
    description: row.annotation ?? null,
    preview: row.preview ?? null,
    file_: row.file_ ?? null,
    map: row.map ?? null,
    content: row.content,
  };
}

export type { ScenarioApiDetail };

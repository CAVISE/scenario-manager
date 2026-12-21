import type {
  ScenarioApiDetail,
  ScenarioGroup,
  ScenarioPayload,
} from './types/IScenarioTypes';
import {
  validateUpdatePayload,
  validateUploadPayload,
} from './scenarioValidation';

export function scenarioGroupsFromPayload(
  scenario: ScenarioPayload['scenario'] | undefined
): ScenarioGroup[] {
  if (!scenario) return [];
  if (Array.isArray(scenario)) return scenario;
  if ('scenario_text' in scenario && Array.isArray(scenario.scenario_text)) {
    return scenario.scenario_text;
  }
  return [];
}

export function scenarioToStoredJson(
  scenario: ScenarioPayload['scenario'] | undefined
): Record<string, unknown> {
  return { scenario_text: scenarioGroupsFromPayload(scenario) };
}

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
    scenario: scenarioToStoredJson(payload.scenario),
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

  const groups = scenarioGroupsFromPayload(payload.scenario);
  return {
    scenario_id: payload.scenario_id,
    ...(payload.revision ? { expected_revision: payload.revision } : {}),
    ...(payload.source_version_number
      ? { source_version_number: payload.source_version_number }
      : {}),
    scenario_name: payload.name_of_scenario ?? undefined,
    annotation: payload.description ?? undefined,
    ...(payload.preview === undefined ? {} : { preview: payload.preview }),
    file_: payload.file_ ?? undefined,
    ...(payload.scenario !== undefined
      ? { scenario: scenarioToStoredJson(groups) }
      : {}),
    map: payload.map ?? undefined,
    explicit_clear: payload.explicit_clear ?? false,
  };
}

export function normalizeLoadedScenario(row: ScenarioApiDetail) {
  const scenarioText = row.scenario_text;
  const groups = Array.isArray(scenarioText)
    ? scenarioText
    : scenarioText &&
        typeof scenarioText === 'object' &&
        'scenario_text' in scenarioText &&
        Array.isArray(
          (scenarioText as { scenario_text: ScenarioGroup[] }).scenario_text
        )
      ? (scenarioText as { scenario_text: ScenarioGroup[] }).scenario_text
      : [];

  return {
    scenario_id: row.scenario_id,
    revision: row.revision,
    name_of_scenario: row.name_of_scenario,
    description: row.annotation ?? null,
    preview: row.preview ?? null,
    file_: row.file_ ?? null,
    map: row.map ?? null,
    scenario: groups.length > 0 ? { scenario_text: groups } : undefined,
  };
}

export type { ScenarioApiDetail };

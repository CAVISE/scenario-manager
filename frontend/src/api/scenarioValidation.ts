import {
  MAX_DESCRIPTION_LEN,
  MAX_NAME_LEN,
  MAX_OPENDRIVE_LEN,
  MAX_PREVIEW_LEN,
  SCENARIO_ID_RE,
} from './constants/scenarioConstants';
import { ValidationResult, type ScenarioPayload } from './types/IScenarioTypes';
import type { ScenarioIdValidationOptions } from './types/scenarioValidationTypes';

export function validateScenarioId(
  id: string | null | undefined,
  { required = false }: ScenarioIdValidationOptions = {}
): ValidationResult {
  const trimmed = id?.trim() ?? '';
  if (!trimmed) {
    return required
      ? { ok: false, message: 'Scenario ID is required.' }
      : { ok: true };
  }
  if (!SCENARIO_ID_RE.test(trimmed)) {
    return {
      ok: false,
      message:
        'Scenario ID must start with a letter or digit and contain only letters, digits, _ and - (max 128).',
    };
  }
  return { ok: true };
}

export function validateScenarioName(
  name: string | null | undefined
): ValidationResult {
  const trimmed = name?.trim() ?? '';
  if (!trimmed) {
    return { ok: false, message: 'Scenario name is required.' };
  }
  if (trimmed.length > MAX_NAME_LEN) {
    return {
      ok: false,
      message: `Scenario name is too long (max ${MAX_NAME_LEN} characters).`,
    };
  }
  return { ok: true };
}

function validateDescription(
  text: string | null | undefined
): ValidationResult {
  if (text && text.length > MAX_DESCRIPTION_LEN) {
    return {
      ok: false,
      message: `Description is too long (max ${MAX_DESCRIPTION_LEN} characters).`,
    };
  }
  return { ok: true };
}

function validateOpenDrive(
  fileContent: string | null | undefined
): ValidationResult {
  if (!fileContent) return { ok: true };
  if (fileContent.length > MAX_OPENDRIVE_LEN) {
    return {
      ok: false,
      message: `OpenDRIVE map is too large (max ${MAX_OPENDRIVE_LEN} characters).`,
    };
  }
  if (!/<\s*OpenDRIVE[\s>]/i.test(fileContent)) {
    return {
      ok: false,
      message: 'Map file must contain OpenDRIVE XML.',
    };
  }
  return { ok: true };
}

function validatePreview(preview: string | null | undefined): ValidationResult {
  if (preview && preview.length > MAX_PREVIEW_LEN) {
    return {
      ok: false,
      message: `Preview image is too large (max ${MAX_PREVIEW_LEN} characters).`,
    };
  }
  return { ok: true };
}

function firstFailure(...checks: ValidationResult[]): ValidationResult {
  return checks.find((c) => !c.ok) ?? { ok: true };
}

export function validateUploadPayload(
  payload: ScenarioPayload,
  scenarioIdInput = ''
): ValidationResult {
  const scenarioId =
    scenarioIdInput.trim() || payload.scenario_id?.trim() || '';
  return firstFailure(
    validateScenarioId(scenarioId),
    validateScenarioName(payload.name_of_scenario),
    validateDescription(payload.description),
    validateOpenDrive(payload.file_),
    validatePreview(payload.preview)
  );
}

export function validateUpdatePayload(
  scenarioId: string,
  payload: Partial<ScenarioPayload>
): ValidationResult {
  return firstFailure(
    validateScenarioId(scenarioId, { required: true }),
    payload.name_of_scenario != null
      ? validateScenarioName(payload.name_of_scenario)
      : { ok: true },
    validateDescription(payload.description),
    validateOpenDrive(payload.file_ ?? null),
    validatePreview(payload.preview)
  );
}

export function validateDeletePayload(scenarioId: string): ValidationResult {
  return validateScenarioId(scenarioId, { required: true });
}

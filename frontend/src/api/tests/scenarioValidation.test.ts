import { describe, expect, it } from 'vitest';
import {
  validateScenarioId,
  validateUploadPayload,
  validateUpdatePayload,
  validateDeletePayload,
} from '../scenarioValidation';
import type { ScenarioPayload } from '../types/IScenarioTypes';
import { scenarioContent } from './scenarioContentFixture';

const OPENDRIVE = '<?xml version="1.0"?>\n<OpenDRIVE></OpenDRIVE>';

const basePayload = (): ScenarioPayload => ({
  scenario_id: 'sc-1',
  name_of_scenario: 'Test scenario',
  description: null,
  preview: null,
  file_: OPENDRIVE,
  scenario: scenarioContent(),
});

describe('scenarioValidation', () => {
  it('rejects invalid scenario id', () => {
    expect(validateScenarioId('bad id!').ok).toBe(false);
  });

  it('accepts valid upload payload', () => {
    expect(validateUploadPayload(basePayload(), 'sc-1').ok).toBe(true);
  });

  it('rejects upload without name', () => {
    const payload = { ...basePayload(), name_of_scenario: '  ' };
    expect(validateUploadPayload(payload).ok).toBe(false);
  });

  it('rejects a file name instead of OpenDRIVE content', () => {
    const payload = { ...basePayload(), file_: 'Town10HD.xodr' };
    expect(validateUploadPayload(payload).ok).toBe(false);
  });

  it('validates update payload with valid scenario_id', () => {
    const result = validateUpdatePayload('sc-1', {
      name_of_scenario: 'Updated scenario',
    });
    expect(result.ok).toBe(true);
  });

  it('validates delete payload with valid scenario_id', () => {
    const result = validateDeletePayload('sc-1');
    expect(result.ok).toBe(true);
  });

  it('rejects delete payload with invalid scenario_id', () => {
    const result = validateDeletePayload('bad id!');
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain('Scenario ID must start with a letter');
    }
  });

  it('rejects delete payload with empty scenario_id', () => {
    const result = validateDeletePayload('');
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain('Scenario ID is required');
    }
  });

  it('validates scenario id when required', () => {
    const result = validateScenarioId('', { required: true });
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.message).toContain('Scenario ID is required');
    }
  });

  it('validates scenario id when not required and empty', () => {
    const result = validateScenarioId('', { required: false });
    expect(result.ok).toBe(true);
  });

  it('validates OpenDRIVE content with correct XML', () => {
    const payload = {
      ...basePayload(),
      file_: '<?xml version="1.0"?>\n<OpenDRIVE version="1.4">\n</OpenDRIVE>',
    };
    const result = validateUploadPayload(payload);
    expect(result.ok).toBe(true);
  });
});

import { describe, expect, it } from 'vitest';
import {
  toUpdateScenarioBody,
  toUploadScenarioBody,
  normalizeLoadedScenario,
} from '../scenarioRequest';
import { ScenarioPayload, ScenarioApiDetail } from '../types/IScenarioTypes';
import {
  sampleScene,
  scenarioContent as content,
} from './scenarioContentFixture';

describe('toUploadScenarioBody', () => {
  it('sends the scenario content as it is', () => {
    const scenario = content();
    const payload: ScenarioPayload = {
      scenario_id: 'sc-1',
      name_of_scenario: 'My scenario',
      description: 'note',
      preview: null,
      file_: null,
      scenario,
    };

    expect(toUploadScenarioBody(payload)).toEqual({
      scenario_id: 'sc-1',
      name_of_scenario: 'My scenario',
      description: 'note',
      preview: undefined,
      file_: undefined,
      scenario,
    });
  });

  it('throws when name is missing', () => {
    const payload: ScenarioPayload = {
      scenario_id: 'sc-1',
      name_of_scenario: null,
      description: null,
      preview: null,
      file_: null,
      scenario: content(),
    };
    expect(() => toUploadScenarioBody(payload)).toThrow(/name/i);
  });

  it('prefers the explicit scenarioIdInput argument over payload.scenario_id', () => {
    const payload: ScenarioPayload = {
      scenario_id: 'payload-id',
      name_of_scenario: 'Scenario',
      description: null,
      preview: null,
      file_: null,
      scenario: content(),
    };

    const body = toUploadScenarioBody(payload, 'explicit-id');

    expect(body.scenario_id).toBe('explicit-id');
  });

  it('includes a selected map in the upload request', () => {
    const body = toUploadScenarioBody({
      scenario_id: 'sc-1',
      name_of_scenario: 'Scenario',
      file_: null,
      scenario: content(),
      map: 'Town05',
    });

    expect(body.map).toBe('Town05');
  });

  it('falls back to payload.scenario_id when scenarioIdInput is not given', () => {
    const payload: ScenarioPayload = {
      scenario_id: 'payload-id',
      name_of_scenario: 'Scenario',
      description: null,
      preview: null,
      file_: null,
      scenario: content(),
    };

    const body = toUploadScenarioBody(payload);

    expect(body.scenario_id).toBe('payload-id');
  });

  it('leaves scenario_id undefined when neither scenarioIdInput nor payload.scenario_id is given', () => {
    const payload: ScenarioPayload = {
      scenario_id: null,
      name_of_scenario: 'Scenario',
      description: null,
      preview: null,
      file_: null,
      scenario: content(),
    };

    const body = toUploadScenarioBody(payload);

    expect(body.scenario_id).toBeUndefined();
  });
});

describe('toUpdateScenarioBody', () => {
  it('includes OpenDRIVE content and allows clearing scenario groups', () => {
    const file = '<OpenDRIVE></OpenDRIVE>';
    expect(
      toUpdateScenarioBody({
        scenario_id: 'sc-1',
        file_: file,
        scenario: content(),
      })
    ).toEqual({
      scenario_id: 'sc-1',
      scenario_name: undefined,
      annotation: undefined,
      preview: undefined,
      file_: file,
      scenario: content(),
      map: undefined,
      explicit_clear: false,
    });
  });

  it('throws with the validation message when scenario_id is empty', () => {
    expect(() =>
      toUpdateScenarioBody({
        scenario_id: '',
        file_: null,
        scenario: content(),
      })
    ).toThrow('Scenario ID is required.');
  });

  it('omits the scenario key entirely when payload.scenario is not given (leaves existing groups untouched)', () => {
    const body = toUpdateScenarioBody({ scenario_id: 'sc-1' });

    expect('scenario' in body).toBe(false);
    expect(body).toEqual({
      scenario_id: 'sc-1',
      scenario_name: undefined,
      annotation: undefined,
      preview: undefined,
      file_: undefined,
      map: undefined,
      explicit_clear: false,
    });
  });

  it('passes through name_of_scenario, description, and preview when given', () => {
    const body = toUpdateScenarioBody({
      scenario_id: 'sc-1',
      name_of_scenario: 'Renamed',
      description: 'note',
      preview: 'data:image/png;base64,AAA',
    });

    expect(body.scenario_name).toBe('Renamed');
    expect(body.annotation).toBe('note');
    expect(body.preview).toBe('data:image/png;base64,AAA');
  });
});

describe('normalizeLoadedScenario', () => {
  const baseRow: ScenarioApiDetail = {
    id: 1,
    revision: 1,
    scenario_id: 'sc-1',
    name_of_scenario: 'My Scenario',
    content: content(),
  };

  it('reads the scenario content the backend returns', () => {
    const scenario = content(sampleScene());

    expect(normalizeLoadedScenario(baseRow).content).toEqual(content());
    expect(
      normalizeLoadedScenario({ ...baseRow, content: scenario }).content
    ).toBe(scenario);
  });

  it('passes through id, name, description, preview, and file_ with null fallbacks', () => {
    const result = normalizeLoadedScenario({
      id: 1,
      revision: 1,
      scenario_id: 'sc-1',
      name_of_scenario: 'My Scenario',
      content: content(),
      annotation: undefined,
      preview: undefined,
      file_: undefined,
    });

    expect(result.scenario_id).toBe('sc-1');
    expect(result.name_of_scenario).toBe('My Scenario');
    expect(result.description).toBeNull();
    expect(result.preview).toBeNull();
    expect(result.file_).toBeNull();
  });

  it('maps annotation to description and preserves preview and file_ values', () => {
    const result = normalizeLoadedScenario({
      ...baseRow,
      annotation: 'note',
      preview: 'data:image/png;base64,AAA',
      file_: '<OpenDRIVE></OpenDRIVE>',
    });

    expect(result.description).toBe('note');
    expect(result.preview).toBe('data:image/png;base64,AAA');
    expect(result.file_).toBe('<OpenDRIVE></OpenDRIVE>');
  });
});

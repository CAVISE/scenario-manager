import { describe, expect, it } from 'vitest';
import backendDefaults from '../../../../../../tests/backend/fixtures/scenario_format/editor_default_settings.json';
import { defaultSimConfig } from './defaultSimConfig';

describe('defaultSimConfig', () => {
  // The backend fills settings a scenario lacks with its own defaults, and
  // its tests pin them to the same file.
  it('matches the defaults of the backend', () => {
    expect(JSON.parse(JSON.stringify(defaultSimConfig))).toEqual(
      backendDefaults
    );
  });
});

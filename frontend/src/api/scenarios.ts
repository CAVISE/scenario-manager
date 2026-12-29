import { api, LARGE_REQUEST_TIMEOUT_MS, scenarioPath } from './client';
import {
  normalizeLoadedScenario,
  toUpdateScenarioBody,
  toUploadScenarioBody,
} from './scenarioRequest';
import { validateDeletePayload } from './scenarioValidation';
import type {
  ScenarioApiDetail,
  ScenarioDetail,
  ScenarioMutationResponse,
  ScenarioPageResponse,
  ScenarioPayload,
  ScenarioVersionDetail,
  ScenarioVersionPage,
} from './types/IScenarioTypes';

export const scenariosApi = {
  create: (payload: ScenarioPayload, scenarioIdInput = '') =>
    api
      .post('api/v1/scenarios', {
        json: toUploadScenarioBody(payload, scenarioIdInput),
        timeout: LARGE_REQUEST_TIMEOUT_MS,
      })
      .json<ScenarioMutationResponse>(),

  listAll: () =>
    api.get('api/v1/scenarios?offset=0&limit=100').json<ScenarioPageResponse>(),

  get: async (id: string): Promise<ScenarioDetail> => {
    const scenario = await api.get(scenarioPath(id)).json<ScenarioApiDetail>();
    return normalizeLoadedScenario(scenario);
  },

  listVersions: (id: string, offset = 0) =>
    api
      .get(`api/v1/scenarios/${encodeURIComponent(id)}/versions`, {
        searchParams: { offset },
      })
      .json<ScenarioVersionPage>(),

  getVersion: async (id: string, number: number): Promise<ScenarioDetail> => {
    const [scenario, version] = await Promise.all([
      api
        .get(`api/v1/scenarios/${encodeURIComponent(id)}`)
        .json<ScenarioApiDetail>(),
      api
        .get(`api/v1/scenarios/${encodeURIComponent(id)}/versions/${number}`)
        .json<ScenarioVersionDetail>(),
    ]);
    return {
      ...normalizeLoadedScenario({
        ...scenario,
        revision: version.number,
        content: version.editor_content,
        file_: version.file_,
        map: version.map,
        preview: version.preview,
      }),
      latestRevision:
        version.id === version.default_version_id
          ? undefined
          : version.latest_revision,
    };
  },

  setDefaultVersion: async (id: string, number: number): Promise<void> => {
    await api.put(`${scenarioPath(id)}/versions/${number}/default`);
  },

  update: (payload: Partial<ScenarioPayload> & { scenario_id: string }) =>
    api
      .patch(scenarioPath(payload.scenario_id), {
        json: toUpdateScenarioBody(payload),
        timeout: LARGE_REQUEST_TIMEOUT_MS,
      })
      .json<ScenarioMutationResponse>(),

  remove: (scenarioId: string) => {
    const validation = validateDeletePayload(scenarioId);
    if (!validation.ok) {
      throw new Error(validation.message);
    }
    return api
      .delete(scenarioPath(scenarioId.trim()))
      .json<ScenarioMutationResponse>();
  },
};

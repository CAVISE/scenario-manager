import { api, LARGE_REQUEST_TIMEOUT_MS, scenarioPath } from './client';
import type {
  SavedRunRequest,
  ScenarioDraft,
  ScenarioPreflightResult,
  StartSimulationResponse,
} from './types/simulationTypes';

/** Checks of the editor's scenario and runs of a saved revision; the backend
 * builds every config. */
export const simulationApi = {
  validate: (request: ScenarioDraft) =>
    api
      .post('api/v1/scenarios/validate', {
        json: request,
        timeout: LARGE_REQUEST_TIMEOUT_MS,
      })
      .json<ScenarioPreflightResult>(),

  run: (scenarioId: string, request: SavedRunRequest) =>
    api
      .post(`${scenarioPath(scenarioId)}/runs`, {
        json: request,
        timeout: LARGE_REQUEST_TIMEOUT_MS,
      })
      .json<StartSimulationResponse>(),
};

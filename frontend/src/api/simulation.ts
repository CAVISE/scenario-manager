import { api, LARGE_REQUEST_TIMEOUT_MS, scenarioPath } from './client';
import type {
  SavedRunRequest,
  ScenarioPreflightResult,
  StartSimulationResponse,
} from './types/simulationTypes';

/** Runs of a saved scenario revision; the backend builds every config. */
export const simulationApi = {
  validate: (scenarioId: string, request: SavedRunRequest) =>
    api
      .post(`${scenarioPath(scenarioId)}/validate`, {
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

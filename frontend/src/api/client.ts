import ky from 'ky';
import { API_URL } from '../VARS';

export const api = ky.create({
  prefixUrl: API_URL,
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
  },
  retry: 0,
});

/** Scenario resources; ids are user-chosen, so they are encoded. */
export const scenarioPath = (scenarioId: string) =>
  `api/v1/scenarios/${encodeURIComponent(scenarioId)}`;

/** Saves, uploads and generated files can carry tens of megabytes. */
export const LARGE_REQUEST_TIMEOUT_MS = 120_000;

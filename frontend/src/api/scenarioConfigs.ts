import { api, LARGE_REQUEST_TIMEOUT_MS, scenarioPath } from './client';
import type {
  ConfigGenerator,
  DownloadedFile,
} from './types/scenarioConfigTypes';

export const scenarioConfigsApi = {
  generators: () =>
    api.get('api/v1/config-generators').json<ConfigGenerator[]>(),

  file: (
    scenarioId: string,
    revision: number,
    generator: string,
    file: string
  ) =>
    download(
      `${scenarioPath(scenarioId)}/configs/${enc(generator)}/${enc(file)}`,
      revision
    ),

  archive: (scenarioId: string, revision: number) =>
    download(`${scenarioPath(scenarioId)}/configs.zip`, revision),
};

const enc = encodeURIComponent;

async function download(
  path: string,
  revision: number
): Promise<DownloadedFile> {
  const response = await api.get(path, {
    searchParams: { revision },
    timeout: LARGE_REQUEST_TIMEOUT_MS,
  });
  return {
    name: attachmentName(response.headers.get('Content-Disposition')),
    content: await response.blob(),
    skipped: (response.headers.get('X-Skipped-Generators') ?? '')
      .split(',')
      .filter(Boolean),
  };
}

function attachmentName(disposition: string | null): string {
  const name = disposition?.match(/filename="([^"]+)"/)?.[1];
  if (!name) throw new Error('The server did not name the downloaded file.');
  return name;
}

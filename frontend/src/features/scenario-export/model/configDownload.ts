import { useQuery } from '@tanstack/react-query';
import { scenarioConfigsApi } from '@/api/scenarioConfigs';
import { saveFile } from '@/shared/lib/saveFile';
import type { SavedScenarioRevision } from '@/entities/scenario';
import {
  getStoredXodrName,
  resolveXodrTextForSimulation,
} from '@editor/hooks/useThreeScene/hooks/useOdrLoader/utils/xodrRepository';

/** One file of one generator, or every file of every generator as a ZIP. */
export type ConfigExportTarget = { generator: string; file: string } | 'all';

export function useConfigGenerators(enabled: boolean) {
  return useQuery({
    queryKey: ['config-generators'],
    queryFn: scenarioConfigsApi.generators,
    enabled,
    staleTime: Infinity,
  });
}

/** Downloads configs the backend built from the saved revision; returns
 * the generators an archive had to leave out. */
export async function downloadConfigs(
  { id, revision }: SavedScenarioRevision,
  target: ConfigExportTarget
): Promise<string[]> {
  const file =
    target === 'all'
      ? await scenarioConfigsApi.archive(id, revision)
      : await scenarioConfigsApi.file(
          id,
          revision,
          target.generator,
          target.file
        );
  saveFile(file.name, file.content);
  return file.skipped;
}

/** Downloads the OpenDRIVE map the editor shows; false when it is missing. */
export async function downloadOpenDrive(map: string): Promise<boolean> {
  const xodr = await resolveXodrTextForSimulation(map);
  if (!xodr) return false;
  saveFile(
    getStoredXodrName(map),
    new Blob([xodr], { type: 'application/xml' })
  );
  return true;
}

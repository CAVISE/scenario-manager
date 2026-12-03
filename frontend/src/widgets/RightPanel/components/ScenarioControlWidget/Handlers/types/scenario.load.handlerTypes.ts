import type { LOADING_STEPS } from '@editor/constants/editorConstants';
import type { NoticeLevel } from '@/shared/ui/AppToast/types/toastTypes';

export type SetNotice = (value: string, level?: NoticeLevel) => void;

export interface LoadScenarioOptions {
  hasId: boolean;
  scenarioIdInput: string;
  setNotice: SetNotice;
  updateSceneGraph: () => void;
  loadFile: (
    fileContent: string,
    x: boolean,
    sourceName?: string
  ) => Promise<boolean>;
  setStep?: (step: keyof typeof LOADING_STEPS) => void;
  isCurrent?: () => boolean;

  initializeMapWhenMissing?: boolean;
}

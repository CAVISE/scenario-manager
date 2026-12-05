import type { EditorTab } from '@widgets/EditorNavigation/types/EditorNavigationTypes';
import type { ConfigExportTarget } from '@scenario-export';

export interface EditorToolbarProps {
  readOnly?: boolean;
  viewerMode?: boolean;
  onWorkspaceChange: (tab: EditorTab) => void;
  onSave: () => Promise<void>;
  onExport: (target: ConfigExportTarget) => void;
  exportDisabled?: boolean;
  onToggleScene?: () => void;
  sceneGraphOpen?: boolean;
  showSceneToggle?: boolean;
  isSaving?: boolean;
}

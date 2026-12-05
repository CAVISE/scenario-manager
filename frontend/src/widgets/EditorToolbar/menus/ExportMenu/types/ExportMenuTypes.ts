import type { ConfigExportTarget } from '@scenario-export';

export interface ExportMenuProps {
  anchorEl: HTMLElement | null;
  disabled: boolean;
  onClose: () => void;
  onExport: (target: ConfigExportTarget) => void;
}

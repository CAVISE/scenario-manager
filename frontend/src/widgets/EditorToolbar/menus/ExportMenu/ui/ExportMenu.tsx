import { ListSubheader, Menu, MenuItem } from '@mui/material';
import { Download as DownloadIcon } from '@mui/icons-material';
import {
  downloadOpenDrive,
  useConfigGenerators,
  type ConfigExportTarget,
} from '@scenario-export';
import { useAppToast } from '@/shared/ui/AppToast';
import { useEditorStore } from '@/store';
import type { ExportMenuProps } from '../types/ExportMenuTypes';

type DownloadMenuItemProps = {
  label: string;
  ariaLabel?: string;
  disabled?: boolean;
  onClick: () => void;
};

function DownloadMenuItem({
  label,
  ariaLabel,
  disabled,
  onClick,
}: DownloadMenuItemProps) {
  return (
    <MenuItem aria-label={ariaLabel} disabled={disabled} onClick={onClick}>
      <DownloadIcon
        fontSize="small"
        className="editor-toolbar__download-icon"
      />
      {label}
    </MenuItem>
  );
}

/** Configs come from the backend catalog, so a new generator shows up here
 * without frontend changes. */
export default function ExportMenu({
  anchorEl,
  disabled,
  onClose,
  onExport,
}: ExportMenuProps) {
  const open = Boolean(anchorEl);
  const { data: generators = [] } = useConfigGenerators(open);
  const toast = useAppToast();
  const choose = (target: ConfigExportTarget) => {
    onClose();
    onExport(target);
  };
  const exportOpenDrive = async () => {
    onClose();
    const map = useEditorStore.getState().simConfig.carla.map;
    if (!(await downloadOpenDrive(map))) {
      toast.error('Failed to export OpenDRIVE: the map is unavailable');
    }
  };

  return (
    <Menu anchorEl={anchorEl} open={open} onClose={onClose}>
      <DownloadMenuItem
        label="All configs (.zip)"
        disabled={disabled}
        onClick={() => choose('all')}
      />
      {generators.flatMap((generator) => [
        <ListSubheader
          key={generator.key}
          className="editor-toolbar__subheader"
        >
          {generator.title}
        </ListSubheader>,
        ...generator.files.map((file) => (
          <DownloadMenuItem
            key={`${generator.key}/${file.key}`}
            label={file.title}
            ariaLabel={`${generator.title}: ${file.title}`}
            disabled={disabled}
            onClick={() => choose({ generator: generator.key, file: file.key })}
          />
        )),
      ])}
      <ListSubheader className="editor-toolbar__subheader">Map</ListSubheader>
      <DownloadMenuItem
        label="OpenDRIVE source (.xodr)"
        onClick={exportOpenDrive}
      />
    </Menu>
  );
}

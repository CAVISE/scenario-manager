import '../../styles/EditorToolbar.scss';
import { Divider, Menu, MenuItem } from '@mui/material';
import { Folder as FolderIcon } from '@mui/icons-material';
import { Save as SaveIcon } from '@mui/icons-material';
import { PlayArrow as PlayArrowIcon } from '@mui/icons-material';
import { Assessment as AssessmentIcon } from '@mui/icons-material';
import { Upload as UploadIcon } from '@mui/icons-material';
import { openMapPicker } from '@/shared/lib/editorMapPickerEvent';
import type { FileMenuProps } from '../types/FileMenuTypes';

export default function FileMenu({
  anchorEl,
  onClose,
  onUpload,
  readOnly,
  viewerMode = false,
  onSave,
  onWorkspaceChange,
}: FileMenuProps) {
  return (
    <Menu anchorEl={anchorEl} open={Boolean(anchorEl)} onClose={onClose}>
      {!viewerMode && (
        <>
          <MenuItem
            disabled={readOnly}
            onClick={() => {
              openMapPicker();
              onClose();
            }}
          >
            <FolderIcon
              fontSize="small"
              className="editor-toolbar__menu-icon"
            />{' '}
            Open...
          </MenuItem>
          <MenuItem
            disabled={readOnly}
            onClick={() => {
              onSave();
              onClose();
            }}
          >
            <SaveIcon fontSize="small" className="editor-toolbar__menu-icon" />{' '}
            Save
          </MenuItem>
          <Divider />
          <MenuItem
            disabled={readOnly}
            onClick={() => {
              onWorkspaceChange('simulation');
              onClose();
            }}
          >
            <PlayArrowIcon
              fontSize="small"
              className="editor-toolbar__menu-icon"
            />{' '}
            Run simulation
          </MenuItem>
        </>
      )}
      <MenuItem
        onClick={() => {
          onWorkspaceChange('results');
          onClose();
        }}
      >
        <AssessmentIcon
          fontSize="small"
          className="editor-toolbar__menu-icon"
        />{' '}
        Results
      </MenuItem>
      {!viewerMode && (
        <>
          <Divider />
          <MenuItem
            disabled={readOnly}
            onClick={() => {
              onUpload();
              onClose();
            }}
          >
            <UploadIcon
              fontSize="small"
              className="editor-toolbar__menu-icon"
            />{' '}
            Upload
          </MenuItem>
        </>
      )}
    </Menu>
  );
}

import { IconButton, Tooltip } from '@mui/material';
import {
  CenterFocusStrong as FocusIcon,
  Map as TopViewIcon,
  ViewInAr as IsometricIcon,
} from '@mui/icons-material';

type ViewPreset = 'top' | 'isometric' | 'focus';

type Props = {
  selectedCount: number;
  onApplyView: (preset: ViewPreset) => void;
};

export function ViewControls({ selectedCount, onApplyView }: Props) {
  return (
    <div className="editor-tool-group" aria-label="Camera view">
      <span className="editor-tool-group-label">View</span>
      <Tooltip title="Top view">
        <IconButton
          size="small"
          aria-label="Top view"
          onClick={() => onApplyView('top')}
        >
          <TopViewIcon fontSize="small" />
        </IconButton>
      </Tooltip>
      <Tooltip title="Isometric view">
        <IconButton
          size="small"
          aria-label="Isometric view"
          onClick={() => onApplyView('isometric')}
        >
          <IsometricIcon fontSize="small" />
        </IconButton>
      </Tooltip>
      <Tooltip title="Focus selected object">
        <span>
          <IconButton
            size="small"
            aria-label="Focus selected object"
            disabled={selectedCount !== 1}
            onClick={() => onApplyView('focus')}
          >
            <FocusIcon fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
    </div>
  );
}

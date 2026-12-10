import { IconButton, Tooltip } from '@mui/material';
import {
  OpenWith as OpenWithIcon,
  RotateRight as RotateRightIcon,
  ZoomOutMap as ZoomOutMapIcon,
} from '@mui/icons-material';

type TransformMode = 'translate' | 'rotate' | 'scale';

type Props = {
  selectedCount: number;
  canTransform: boolean;
  transformMode: TransformMode;
  onModeChange: (mode: TransformMode) => void;
};

const modes = [
  { mode: 'translate', label: 'Move', icon: <OpenWithIcon fontSize="small" /> },
  {
    mode: 'rotate',
    label: 'Rotate',
    icon: <RotateRightIcon fontSize="small" />,
  },
  { mode: 'scale', label: 'Scale', icon: <ZoomOutMapIcon fontSize="small" /> },
] as const;

export function TransformModeGroup({
  selectedCount,
  canTransform,
  transformMode,
  onModeChange,
}: Props) {
  return (
    <div className="editor-tool-group" aria-label="Transform selection">
      <span className="editor-tool-group-label">Select</span>
      {modes.map(({ mode, label, icon }) => (
        <Tooltip
          key={mode}
          title={
            selectedCount > 1
              ? 'Use common properties to edit the selection'
              : selectedCount === 0
                ? 'Select an object first'
                : label
          }
        >
          <span>
            <IconButton
              size="small"
              color={transformMode === mode ? 'primary' : 'default'}
              onClick={() => onModeChange(mode)}
              disabled={!canTransform}
              aria-label={`Transform ${mode}`}
              data-testid={`transform-${mode}`}
            >
              {icon}
            </IconButton>
          </span>
        </Tooltip>
      ))}
    </div>
  );
}

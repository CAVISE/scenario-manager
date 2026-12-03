import { useState } from 'react';
import type * as THREE from 'three';
import {
  Button,
  IconButton,
  ListItemIcon,
  Menu,
  MenuItem,
  Tooltip,
} from '@mui/material';
import {
  OpenWith as OpenWithIcon,
  RotateRight as RotateRightIcon,
  ZoomOutMap as ZoomOutMapIcon,
  DirectionsCar as CarIcon,
  AddLocation as RsuIcon,
  Apartment as BuildingIcon,
  AccessibilityNew as PedestrianIcon,
  Timeline as WaypointIcon,
  Add as AddIcon,
  ViewInAr as IsometricIcon,
  CenterFocusStrong as FocusIcon,
  Map as TopViewIcon,
} from '@mui/icons-material';
import { useTransformMode } from '@editor/hooks/useEditorEngine/useTransformMode';
import { useEditorRefs, useHooks } from '@editor/context';
import { useEditorStore } from '@/store';
import type { EditorTransformControlsProps } from '../types/EditorTransformControlsTypes';
import { applyCameraPreset } from '../model/cameraPresets';
import { invalidateEditorScene } from '@editor/lib/invalidateEditorScene';
import { EditorObjectActions } from './EditorObjectActions';

export const EditorTransformControls = ({
  readOnly = false,
  viewerMode = false,
}: EditorTransformControlsProps) => {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [choosingRsu, setChoosingRsu] = useState(false);
  const selectedRsuModel = useEditorStore((s) => s.selectedRsuModel);
  const setSelectedRsuModel = useEditorStore((s) => s.setSelectedRsuModel);
  const { transformControlsRef, threeRef } = useEditorRefs();
  const {
    handleAddCar,
    handleAddRSU,
    handleAddPedestrian,
    handleStartRoutePointPlacement,
    handleSetBuildingMode,
  } = useHooks();
  const { transformMode, handleSetMode } =
    useTransformMode(transformControlsRef);
  const selectedIds = useEditorStore((s) => s.selectedIds);
  const selectedCar = useEditorStore(
    (s) =>
      s.selectedIds.length === 1 &&
      s.cars.some((car) => car.id === s.selectedIds[0])
  );
  const canTransform = !readOnly && selectedIds.length === 1;
  const applyView = (preset: 'top' | 'isometric' | 'focus') => {
    const three = threeRef.current;
    if (!three) return;
    const focusedObject = (
      three.transformControls as unknown as { object?: THREE.Object3D }
    ).object;
    applyCameraPreset(preset, three.camera, three.controls, focusedObject);
    invalidateEditorScene();
  };
  const addActions = [
    {
      label: 'Vehicle',
      icon: <CarIcon fontSize="small" />,
      action: handleAddCar,
    },
    {
      label: 'RSU',
      icon: <RsuIcon fontSize="small" />,
      action: () => setChoosingRsu(true),
      submenu: true,
    },
    {
      label: 'Building',
      icon: <BuildingIcon fontSize="small" />,
      action: () => handleSetBuildingMode(true),
    },
    {
      label: 'Pedestrian',
      icon: <PedestrianIcon fontSize="small" />,
      action: handleAddPedestrian,
    },
    {
      label: selectedCar ? 'Waypoint' : 'Waypoint — select a vehicle',
      icon: <WaypointIcon fontSize="small" />,
      action: handleStartRoutePointPlacement,
      disabled: !selectedCar,
    },
  ];

  return (
    <div className="editor-transform-tools" data-testid="transform-controls">
      {!viewerMode && (
        <>
          <div className="editor-tool-group" aria-label="Transform selection">
            <span className="editor-tool-group-label">Select</span>
            {(
              [
                {
                  mode: 'translate',
                  label: 'Move',
                  icon: <OpenWithIcon fontSize="small" />,
                },
                {
                  mode: 'rotate',
                  label: 'Rotate',
                  icon: <RotateRightIcon fontSize="small" />,
                },
                {
                  mode: 'scale',
                  label: 'Scale',
                  icon: <ZoomOutMapIcon fontSize="small" />,
                },
              ] as const
            ).map(({ mode, label, icon }) => (
              <Tooltip
                key={mode}
                title={
                  selectedIds.length > 1
                    ? 'Use common properties to edit the selection'
                    : selectedIds.length === 0
                      ? 'Select an object first'
                      : label
                }
              >
                <span>
                  <IconButton
                    size="small"
                    color={transformMode === mode ? 'primary' : 'default'}
                    onClick={() => handleSetMode(mode)}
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
          <span className="editor-tools-divider" />
          <EditorObjectActions readOnly={readOnly} />
          <span className="editor-tools-divider" />
        </>
      )}
      <div className="editor-tool-group" aria-label="Camera view">
        <span className="editor-tool-group-label">View</span>
        <Tooltip title="Top view">
          <IconButton size="small" onClick={() => applyView('top')}>
            <TopViewIcon fontSize="small" />
          </IconButton>
        </Tooltip>
        <Tooltip title="Isometric view">
          <IconButton size="small" onClick={() => applyView('isometric')}>
            <IsometricIcon fontSize="small" />
          </IconButton>
        </Tooltip>
        <Tooltip title="Focus selected object">
          <span>
            <IconButton
              size="small"
              disabled={selectedIds.length !== 1}
              onClick={() => applyView('focus')}
            >
              <FocusIcon fontSize="small" />
            </IconButton>
          </span>
        </Tooltip>
      </div>
      {!viewerMode && (
        <>
          <span className="editor-tools-divider" />
          <div className="editor-tool-group" aria-label="Add object">
            <span className="editor-tool-group-label">Add</span>
            <Button
              size="small"
              startIcon={<AddIcon />}
              aria-haspopup="menu"
              aria-expanded={Boolean(anchor)}
              onClick={(event) => {
                setChoosingRsu(false);
                setAnchor(event.currentTarget);
              }}
            >
              Add object
            </Button>
          </div>
        </>
      )}
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor) && !readOnly}
        onClose={() => setAnchor(null)}
      >
        {choosingRsu
          ? (
              [
                { model: 'hydrant', label: 'Hydrant' },
                { model: 'traffic-light', label: 'Traffic light' },
              ] as const
            ).map(({ model, label }) => (
              <MenuItem
                key={model}
                selected={selectedRsuModel === model}
                onClick={() => {
                  setSelectedRsuModel(model);
                  setAnchor(null);
                  handleAddRSU();
                }}
              >
                {label}
              </MenuItem>
            ))
          : addActions.map(({ label, icon, action, disabled, submenu }) => (
              <MenuItem
                key={label}
                disabled={disabled || readOnly}
                aria-haspopup={submenu ? 'menu' : undefined}
                onClick={() => {
                  if (!submenu) setAnchor(null);
                  action();
                }}
              >
                <ListItemIcon>{icon}</ListItemIcon>
                {label}
              </MenuItem>
            ))}
      </Menu>
    </div>
  );
};

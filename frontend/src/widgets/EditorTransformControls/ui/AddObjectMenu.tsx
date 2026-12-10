import { useState } from 'react';
import {
  Add as AddIcon,
  CheckCircleRounded as CheckIcon,
} from '@mui/icons-material';
import { Button, ListItemIcon, Menu, MenuItem, Tooltip } from '@mui/material';
import { useHooks } from '@editor/context';
import { useEditorStore } from '@/store';
import type { CarVisualModel } from '@/entities/vehicle';
import {
  getAddObjectActions,
  rsuOptions,
  vehicleOptions,
} from '../model/objectOptions';

type Props = {
  readOnly: boolean;
  selectedCar: boolean;
};

export function AddObjectMenu({ readOnly, selectedCar }: Props) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [choosingCar, setChoosingCar] = useState(false);
  const [choosingRsu, setChoosingRsu] = useState(false);
  const selectedCarVisualModel = useEditorStore(
    (state) => state.selectedCarVisualModel
  );
  const setSelectedCarVisualModel = useEditorStore(
    (state) => state.setSelectedCarVisualModel
  );
  const selectedRsuModel = useEditorStore((state) => state.selectedRsuModel);
  const setSelectedRsuModel = useEditorStore(
    (state) => state.setSelectedRsuModel
  );
  const {
    handleAddCar,
    handleAddRSU,
    handleAddPedestrian,
    handleStartRoutePointPlacement,
    handleSetBuildingMode,
  } = useHooks();

  const closeMenu = () => {
    setAnchor(null);
    setChoosingCar(false);
    setChoosingRsu(false);
  };

  const actions = getAddObjectActions(selectedCar, {
    onVehicle: () => setChoosingCar(true),
    onRsu: () => setChoosingRsu(true),
    onBuilding: () => handleSetBuildingMode(true),
    onPedestrian: handleAddPedestrian,
    onWaypoint: handleStartRoutePointPlacement,
  });

  return (
    <>
      <div className="editor-tool-group" aria-label="Add object">
        <span className="editor-tool-group-label">Add</span>
        <Tooltip title="Add a vehicle, RSU, building, pedestrian or waypoint">
          <Button
            size="small"
            startIcon={<AddIcon />}
            aria-label="Add object"
            aria-haspopup="menu"
            aria-expanded={Boolean(anchor)}
            onClick={(event) => {
              setChoosingCar(false);
              setChoosingRsu(false);
              setAnchor(event.currentTarget);
            }}
          >
            Add object
          </Button>
        </Tooltip>
      </div>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor) && !readOnly}
        onClose={closeMenu}
      >
        {choosingCar
          ? vehicleOptions.map(
              ({ model, label, description, asset, tone, icon }) => (
                <MenuItem
                  key={model}
                  selected={selectedCarVisualModel === model}
                  aria-label={label}
                  className={`editor-object-option editor-object-option--${tone}`}
                  onClick={() => {
                    setSelectedCarVisualModel(model as CarVisualModel);
                    closeMenu();
                    handleAddCar();
                  }}
                >
                  <span
                    className="editor-object-option__preview"
                    aria-hidden="true"
                  >
                    {icon}
                  </span>
                  <span className="editor-object-option__content">
                    <span className="editor-object-option__title">{label}</span>
                    <span className="editor-object-option__description">
                      {description}
                    </span>
                    <span className="editor-object-option__asset">{asset}</span>
                  </span>
                  {selectedCarVisualModel === model && (
                    <CheckIcon
                      className="editor-object-option__check"
                      fontSize="small"
                    />
                  )}
                </MenuItem>
              )
            )
          : choosingRsu
            ? rsuOptions.map(
                ({ model, label, description, asset, tone, icon }) => (
                  <MenuItem
                    key={model}
                    selected={selectedRsuModel === model}
                    aria-label={label}
                    className={`editor-object-option editor-object-option--${tone}`}
                    onClick={() => {
                      setSelectedRsuModel(model);
                      closeMenu();
                      handleAddRSU();
                    }}
                  >
                    <span
                      className="editor-object-option__preview"
                      aria-hidden="true"
                    >
                      {icon}
                    </span>
                    <span className="editor-object-option__content">
                      <span className="editor-object-option__title">
                        {label}
                      </span>
                      <span className="editor-object-option__description">
                        {description}
                      </span>
                      <span className="editor-object-option__asset">
                        {asset}
                      </span>
                    </span>
                    {selectedRsuModel === model && (
                      <CheckIcon
                        className="editor-object-option__check"
                        fontSize="small"
                      />
                    )}
                  </MenuItem>
                )
              )
            : actions.map(({ label, icon, action, disabled, submenu }) => (
                <MenuItem
                  key={label}
                  disabled={disabled || readOnly}
                  aria-haspopup={submenu ? 'menu' : undefined}
                  onClick={() => {
                    if (submenu) {
                      action();
                    } else {
                      closeMenu();
                      action();
                    }
                  }}
                >
                  <ListItemIcon>{icon}</ListItemIcon>
                  {label}
                </MenuItem>
              ))}
      </Menu>
    </>
  );
}

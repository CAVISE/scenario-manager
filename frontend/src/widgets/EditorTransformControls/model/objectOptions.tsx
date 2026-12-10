import type { ReactElement } from 'react';
import { CaviseIcon } from '@/shared/ui/Iconography';

export const vehicleOptions = [
  {
    model: 'legacy',
    label: 'Legacy vehicle',
    description: 'Classic body for compatibility',
    asset: 'Car.obj',
    tone: 'legacy',
    icon: <CaviseIcon name="vehicle" size="lg" />,
  },
  {
    model: 'car2',
    label: 'Detailed vehicle',
    description: 'Detailed 3D model',
    asset: 'car2.glb',
    tone: 'car2',
    icon: <CaviseIcon name="vehicle" size="lg" />,
  },
] as const;

export const rsuOptions = [
  {
    model: 'hydrant',
    label: 'Hydrant',
    description: 'Roadside hydrant',
    asset: 'hydrant.glb',
    tone: 'hydrant',
    icon: <CaviseIcon name="sensor" size="lg" />,
  },
  {
    model: 'traffic-light',
    label: 'Traffic light',
    description: 'Traffic signal object',
    asset: 'pedestrian_traffic_light.glb',
    tone: 'traffic-light',
    icon: <CaviseIcon name="rsu" size="lg" />,
  },
] as const;

export type AddObjectAction = {
  label: string;
  icon: ReactElement;
  action: () => void;
  disabled?: boolean;
  submenu?: boolean;
};

export function getAddObjectActions(
  selectedCar: boolean,
  actions: {
    onVehicle: () => void;
    onRsu: () => void;
    onBuilding: () => void;
    onPedestrian: () => void;
    onWaypoint: () => void;
  }
): AddObjectAction[] {
  return [
    {
      label: 'Vehicle',
      icon: <CaviseIcon name="vehicle" size="md" />,
      action: actions.onVehicle,
      submenu: true,
    },
    {
      label: 'RSU',
      icon: <CaviseIcon name="rsu" size="md" />,
      action: actions.onRsu,
      submenu: true,
    },
    {
      label: 'Building',
      icon: <CaviseIcon name="building" size="md" />,
      action: actions.onBuilding,
    },
    {
      label: 'Pedestrian',
      icon: <CaviseIcon name="pedestrian" size="md" />,
      action: actions.onPedestrian,
    },
    {
      label: selectedCar ? 'Waypoint' : 'Waypoint — select a vehicle',
      icon: <CaviseIcon name="waypoint" size="md" />,
      action: actions.onWaypoint,
      disabled: !selectedCar,
    },
  ];
}

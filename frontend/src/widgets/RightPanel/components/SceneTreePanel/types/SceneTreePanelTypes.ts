import type { EntityKind } from '@/store/types/sceneEntityTypes';
import type { CaviseIconName } from '@/shared/ui/Iconography';

export type SceneTypeName =
  'Car' | 'RSU' | 'Building' | 'Lidar' | 'Point' | 'Pedestrian';

export interface SceneTypeMeta {
  icon: CaviseIconName;
  tone:
    | 'vehicle'
    | 'rsu'
    | 'building'
    | 'sensor'
    | 'waypoint'
    | 'pedestrian'
    | 'default';
  label: string;
}

export interface NavigationNode {
  id: string;
  name: string;
  kind?: EntityKind;
  groupKind?: EntityKind;
  children?: NavigationNode[];
}

export interface SceneTreePanelProps {
  readOnly?: boolean;
}

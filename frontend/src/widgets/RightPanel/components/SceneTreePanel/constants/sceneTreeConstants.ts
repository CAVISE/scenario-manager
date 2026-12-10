import type { EntityKind } from '@/store/types/sceneEntityTypes';
import type {
  SceneTypeMeta,
  SceneTypeName,
} from '../types/SceneTreePanelTypes';

export const ENTITY_TYPE_KEYS: Record<EntityKind, SceneTypeName> = {
  car: 'Car',
  rsu: 'RSU',
  building: 'Building',
  pedestrian: 'Pedestrian',
  point: 'Point',
  lidar: 'Lidar',
};

export const TYPE_META: Record<SceneTypeName, SceneTypeMeta> = {
  Car: { icon: 'vehicle', tone: 'vehicle', label: 'CAR' },
  RSU: { icon: 'rsu', tone: 'rsu', label: 'RSU' },
  Building: { icon: 'building', tone: 'building', label: 'BLD' },
  Lidar: { icon: 'sensor', tone: 'sensor', label: 'LDR' },
  Point: { icon: 'waypoint', tone: 'waypoint', label: 'WPT' },
  Pedestrian: { icon: 'pedestrian', tone: 'pedestrian', label: 'HMN' },
};

export const DEFAULT_TYPE_META: SceneTypeMeta = {
  icon: 'apartment',
  tone: 'default',
  label: 'OBJ',
};

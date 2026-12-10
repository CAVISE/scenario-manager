import type { ComponentType } from 'react';
import SvgIcon from '@mui/material/SvgIcon';
import type { SvgIconProps } from '@mui/material/SvgIcon';
import {
  AccountTreeOutlined,
  AddOutlined,
  AccessTimeOutlined,
  AssessmentOutlined,
  ApartmentOutlined,
  ArrowForwardOutlined,
  BuildOutlined,
  CheckCircleOutlineOutlined,
  CloseOutlined,
  ContentCopyOutlined,
  DashboardOutlined,
  DeleteOutlineOutlined,
  EditOutlined,
  ErrorOutlineOutlined,
  FileDownloadOutlined,
  FileUploadOutlined,
  FilterListOutlined,
  FolderOutlined,
  GroupOutlined,
  HistoryOutlined,
  HomeOutlined,
  InfoOutlined,
  KeyboardArrowDown,
  LocationOnOutlined,
  LockOutlined,
  LogoutOutlined,
  MapOutlined,
  MenuOpenOutlined,
  MoreHorizOutlined,
  NetworkCheckOutlined,
  OpenInNewOutlined,
  PauseOutlined,
  PeopleOutlined,
  PlayArrowRounded,
  RefreshOutlined,
  RedoOutlined,
  RouteOutlined,
  SearchOutlined,
  SaveOutlined,
  SecurityOutlined,
  SettingsOutlined,
  SortOutlined,
  StopOutlined,
  StorageOutlined,
  TimelineOutlined,
  TuneOutlined,
  UndoOutlined,
  ViewInArOutlined,
  VisibilityOffOutlined,
  VisibilityOutlined,
  WarningAmberOutlined,
} from '@mui/icons-material';
import './Iconography.scss';

const CaviseVehicleIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <path
      d="M7 13.5 9.2 8.8c.3-.7 1-1.2 1.8-1.2h10c.8 0 1.5.5 1.8 1.2l2.2 4.7h1.1c1.1 0 1.9.9 1.9 1.9v5.4c0 .7-.5 1.2-1.2 1.2h-1.5v1.4c0 .7-.5 1.2-1.2 1.2h-1.1c-.7 0-1.2-.5-1.2-1.2V22H10.2v1.4c0 .7-.5 1.2-1.2 1.2H7.9c-.7 0-1.2-.5-1.2-1.2V22H5.2C4.5 22 4 21.5 4 20.8v-5.4c0-1.1.9-1.9 1.9-1.9H7Z"
      fill="currentColor"
      fillOpacity=".12"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinejoin="round"
    />
    <path
      d="m9 13.5 1.5-3.2c.2-.4.6-.7 1.1-.7h8.6c.5 0 .9.3 1.1.7l1.5 3.2H9Z"
      fill="currentColor"
      fillOpacity=".3"
    />
    <circle cx="8.5" cy="18" r="1.6" fill="currentColor" />
    <circle cx="23.5" cy="18" r="1.6" fill="currentColor" />
    <path
      d="M13 16h6"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CaviseBuildingIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <path
      d="M5.5 26V8.2L16 5l10.5 3.2V26H5.5Z"
      fill="currentColor"
      fillOpacity=".1"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinejoin="round"
    />
    <path
      d="M9 11h3v3H9zm5 0h3v3h-3zm5 0h3v3h-3zM9 17h3v3H9zm5 0h3v3h-3zm5 0h3v3h-3z"
      fill="currentColor"
    />
    <path d="M14 26v-3.8h4V26" fill="currentColor" fillOpacity=".28" />
    <path
      d="M4 26h24"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CaviseRsuIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <circle cx="16" cy="6.5" r="2.3" fill="currentColor" />
    <path
      d="M14.7 9h2.6v13h-2.6zM10 25h12"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
    <path
      d="M11.5 11.5a6.4 6.4 0 0 1 0 9M20.5 11.5a6.4 6.4 0 0 0 0 9"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
    <path
      d="M8.2 8.2a11 11 0 0 1 0 15.6M23.8 8.2a11 11 0 0 0 0 15.6"
      fill="none"
      stroke="currentColor"
      strokeOpacity=".55"
      strokeWidth="1.3"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CavisePedestrianIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <circle cx="16" cy="6.5" r="2.7" fill="currentColor" />
    <path
      d="m14.7 10.2 1.3 6.1 4.3 3.3M15.9 16.2l-4.1 3.8M14.8 22l-3.2 5M17.2 22l4 4.8"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <path
      d="M11.6 12.8 19 11"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CaviseSensorIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <path
      d="M7 23.5h18M10 23.5l4.6-11h2.8l4.6 11"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <path
      d="M16 12.5V7M13 7h6"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
    <path
      d="M10 9.5a8.6 8.6 0 0 1 12 0M12.7 12a4.8 4.8 0 0 1 6.6 0"
      fill="none"
      stroke="currentColor"
      strokeOpacity=".58"
      strokeWidth="1.3"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CaviseWaypointIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <path
      d="M16 27s7-7.2 7-13.1A7 7 0 0 0 9 13.9C9 19.8 16 27 16 27Z"
      fill="currentColor"
      fillOpacity=".12"
      stroke="currentColor"
      strokeWidth="1.7"
    />
    <circle cx="16" cy="14" r="2.8" fill="currentColor" />
  </SvgIcon>
);

const CaviseSimulationIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <circle
      cx="16"
      cy="16"
      r="11"
      fill="currentColor"
      fillOpacity=".1"
      stroke="currentColor"
      strokeWidth="1.7"
    />
    <path d="m14 11.5 7 4.5-7 4.5v-9Z" fill="currentColor" />
    <path
      d="M9 7.8 7.2 6M23 7.8 24.8 6M9 24.2 7.2 26M23 24.2l1.8 1.8"
      stroke="currentColor"
      strokeOpacity=".55"
      strokeWidth="1.3"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const CaviseResearchIcon = (props: SvgIconProps) => (
  <SvgIcon {...props} viewBox="0 0 32 32">
    <path
      d="M12 5h8M14 5v7l-6.2 11.2A1.9 1.9 0 0 0 9.5 26h13a1.9 1.9 0 0 0 1.7-2.8L18 12V5"
      fill="currentColor"
      fillOpacity=".1"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinejoin="round"
    />
    <path
      d="M11.2 20h9.6l2 3.7c.4.8-.2 1.7-1.1 1.7H10.3c-.9 0-1.5-.9-1.1-1.7l2-3.7Z"
      fill="currentColor"
      fillOpacity=".3"
    />
    <path
      d="M12.5 17h7"
      stroke="currentColor"
      strokeOpacity=".55"
      strokeWidth="1.3"
      strokeLinecap="round"
    />
  </SvgIcon>
);

const iconRegistry = {
  account: GroupOutlined,
  accountTree: AccountTreeOutlined,
  add: AddOutlined,
  arrowForward: ArrowForwardOutlined,
  appearance: TuneOutlined,
  assessment: AssessmentOutlined,
  building: CaviseBuildingIcon,
  build: BuildOutlined,
  clock: AccessTimeOutlined,
  check: CheckCircleOutlineOutlined,
  close: CloseOutlined,
  data: StorageOutlined,
  delete: DeleteOutlineOutlined,
  dashboard: DashboardOutlined,
  duplicate: ContentCopyOutlined,
  edit: EditOutlined,
  error: ErrorOutlineOutlined,
  experiments: CaviseResearchIcon,
  export: FileDownloadOutlined,
  filter: FilterListOutlined,
  home: HomeOutlined,
  import: FileUploadOutlined,
  info: InfoOutlined,
  lock: LockOutlined,
  map: MapOutlined,
  network: NetworkCheckOutlined,
  openInNew: OpenInNewOutlined,
  more: MoreHorizOutlined,
  pause: PauseOutlined,
  pedestrian: CavisePedestrianIcon,
  play: PlayArrowRounded,
  replay: HistoryOutlined,
  refresh: RefreshOutlined,
  redo: RedoOutlined,
  results: AssessmentOutlined,
  route: RouteOutlined,
  search: SearchOutlined,
  sort: SortOutlined,
  rsu: CaviseRsuIcon,
  save: SaveOutlined,
  scenarios: FolderOutlined,
  security: SecurityOutlined,
  sensor: CaviseSensorIcon,
  settings: SettingsOutlined,
  simulation: CaviseSimulationIcon,
  stop: StopOutlined,
  timeline: TimelineOutlined,
  undo: UndoOutlined,
  vehicle: CaviseVehicleIcon,
  visibility: VisibilityOutlined,
  visibilityOff: VisibilityOffOutlined,
  waypoint: CaviseWaypointIcon,
  warning: WarningAmberOutlined,
  workspace: ViewInArOutlined,
  menu: MenuOpenOutlined,
  chevronDown: KeyboardArrowDown,
  signOut: LogoutOutlined,
  users: PeopleOutlined,
  location: LocationOnOutlined,
  apartment: ApartmentOutlined,
} as const satisfies Record<string, ComponentType<SvgIconProps>>;

export type CaviseIconName = keyof typeof iconRegistry;
export type CaviseIconSize = 'xs' | 'sm' | 'md' | 'lg' | 'xl';

export interface CaviseIconProps extends Omit<SvgIconProps, 'fontSize'> {
  name: CaviseIconName;
  size?: CaviseIconSize;
  label?: string;
}

export function CaviseIcon({
  name,
  size = 'md',
  label,
  className,
  ...props
}: CaviseIconProps) {
  const Icon = iconRegistry[name];
  return (
    <Icon
      {...props}
      className={`cavise-icon cavise-icon--${size}${className ? ` ${className}` : ''}`}
      aria-hidden={label ? undefined : true}
      aria-label={label}
      data-icon={name}
    />
  );
}

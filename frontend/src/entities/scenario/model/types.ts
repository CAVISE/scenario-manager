export type CarlaWeather =
  | 'CloudyNoon'
  | 'ClearNoon'
  | 'WetNoon'
  | 'WetCloudyNoon'
  | 'SoftRainNoon'
  | 'MidRainyNoon'
  | 'HardRainNoon'
  | 'ClearSunset'
  | 'CloudySunset'
  | 'WetSunset'
  | 'WetCloudySunset'
  | 'SoftRainSunset'
  | 'MidRainSunset'
  | 'HardRainSunset';

export type Scenario = {
  id: string;
  revision?: number;
  latestRevision?: number;
  name: string;
  weather: string;
  description: string;
  file_: string | null;
};

/** A scenario as it is stored on the backend at a given revision. */
export type SavedScenarioRevision = { id: string; revision: number };

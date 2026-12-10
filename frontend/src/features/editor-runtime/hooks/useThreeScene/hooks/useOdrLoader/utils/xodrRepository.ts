import { CACHE_KEY } from '../../../constants/openDriveConstants';
import { readXodrFromIndexedDb, writeXodrToIndexedDb } from './xodrIndexedDb';

const XODR_EXT = '.xodr';
const MAP_NAME_KEY = 'cached_xodr_name';
const LEGACY_CONTENT_CACHE_KEY = 'cached_xodr_content';
export const DEFAULT_XODR = 'data.xodr';
export const LARGE_XODR = 'osm-area-20261021.viewer.xodr';

const CARLA_MAPS = [
  'Town01',
  'Town02',
  'Town03',
  'Town04',
  'Town05',
  'Town06',
  'Town07',
  'Town10HD',
  'Town10HD_Opt',
  'TownBig',
  'osm-area.viewer',
  'osm-area-20261021.viewer',
  'osm-area-valid-20261029',
  'osm-area-20261030-certified.viewer',
  'strogino_modified_viewer',
  'strogino-valid-20261029',
  'strogino-smoke-certified.viewer',
] as const;

function generateMapAliases(): Record<string, string[]> {
  const aliases: Record<string, string[]> = {};

  for (const map of CARLA_MAPS) {
    const lower = map.toLowerCase();

    const base = map.replace('_Opt', '');
    if (!aliases[lower]) {
      aliases[lower] = [];
    }
    aliases[lower].push(map);

    if (map !== base && !aliases[base.toLowerCase()]) {
      aliases[base.toLowerCase()] = [base];
    }
  }

  return aliases;
}

const MAP_ALIASES = generateMapAliases();

let cachedXodrContent: string | null = null;

const LOCAL_STORAGE_MAX_CHARS = 2 * 1024 * 1024;

export async function initXodrCacheFromIndexedDb(): Promise<void> {
  if (cachedXodrContent) return;
  const stored = await readXodrFromIndexedDb();
  if (stored && isOpenDrive(stored)) cachedXodrContent = stored;
}

function withXodrExtension(value: string): string {
  const normalized = value.trim();
  if (
    !normalized ||
    normalized.includes('<') ||
    normalized.includes('>') ||
    normalized.includes('\n') ||
    normalized.includes('\r')
  ) {
    return DEFAULT_XODR;
  }
  return normalized.toLowerCase().endsWith(XODR_EXT)
    ? normalized
    : `${normalized}${XODR_EXT}`;
}

function stripExt(value: string): string {
  return value.toLowerCase().endsWith(XODR_EXT)
    ? value.slice(0, -XODR_EXT.length)
    : value;
}

function normalizeMapName(mapName: string): string {
  const lower = mapName.toLowerCase().replace('.xodr', '');

  for (const map of CARLA_MAPS) {
    if (
      map.toLowerCase() === lower ||
      map.toLowerCase() === lower.replace('_opt', '')
    ) {
      return map;
    }
  }

  return mapName;
}

function buildCandidates(mapName: string): string[] {
  const normalized = withXodrExtension(mapName);
  const base = stripExt(normalized);
  const lowerBase = base.toLowerCase();

  const aliases = MAP_ALIASES[lowerBase] ?? [];
  const candidates = [
    normalized,
    `${base}_Opt${XODR_EXT}`,
    ...aliases.map((name) => withXodrExtension(name)),
    DEFAULT_XODR,
  ];

  for (const map of CARLA_MAPS) {
    if (map.toLowerCase() === lowerBase) continue;
    candidates.push(withXodrExtension(map));
  }

  return [...new Set(candidates)];
}

export function isOpenDrive(text: string): boolean {
  return /<\s*OpenDRIVE[\s>]/i.test(text);
}

export function setStoredXodrName(mapName: string): string {
  const normalized = withXodrExtension(mapName);
  localStorage.setItem(MAP_NAME_KEY, normalized);
  return normalized;
}

export function clearStoredXodrName(): void {
  localStorage.removeItem(MAP_NAME_KEY);
}

export function getStoredXodrName(fallbackMapName?: string): string {
  const storedName = localStorage.getItem(MAP_NAME_KEY);
  if (storedName?.trim()) return withXodrExtension(storedName);

  const stored = localStorage.getItem(CACHE_KEY);
  if (stored?.trim() && !isOpenDrive(stored)) {
    return withXodrExtension(stored);
  }

  const fallback = fallbackMapName ?? 'Town10HD';
  const normalized = normalizeMapName(fallback);
  return withXodrExtension(normalized);
}

export function isLargeXodrSelected(): boolean {
  return getStoredXodrName() === LARGE_XODR;
}

export async function fetchXodrText(mapName: string): Promise<string> {
  const candidates = buildCandidates(mapName);
  for (const candidate of candidates) {
    const response = await fetch(`./${candidate}`);
    if (!response.ok) continue;
    const text = await response.text();
    if (isOpenDrive(text)) return text;
  }
  throw new Error(`Failed to load valid OpenDRIVE map for: ${mapName}`);
}

export function getCachedXodrContent(): string | null {
  if (cachedXodrContent) return cachedXodrContent;

  const stored =
    localStorage.getItem(CACHE_KEY) ??
    localStorage.getItem(LEGACY_CONTENT_CACHE_KEY);
  if (stored && isOpenDrive(stored)) return stored;

  return null;
}

export function setCachedCustomXodrContent(content: string): void {
  cachedXodrContent = content;
  if (content.length <= LOCAL_STORAGE_MAX_CHARS) {
    try {
      localStorage.setItem(CACHE_KEY, content);
    } catch (error) {
      console.warn('Failed to cache OpenDRIVE map in localStorage.', error);
    }
  } else {
    localStorage.removeItem(CACHE_KEY);
  }
  void writeXodrToIndexedDb(content);
}

export async function resolveXodrTextForSimulation(
  fallbackMapName?: string
): Promise<string | undefined> {
  const cached = getCachedXodrContent();
  if (cached) return cached;

  try {
    return await fetchXodrText(getStoredXodrName(fallbackMapName));
  } catch (e) {
    console.error(e);
    return undefined;
  }
}

/**
 * CARLA's OpenDRIVE file of each editor map (named without .xodr) that CARLA
 * loads from another file; the same maps as _CARLA_MAP_OF_EDITOR_MAP in the
 * backend's app/maps/catalog.py.
 */
const CARLA_XODR_OF_EDITOR_MAP: Readonly<Record<string, string>> = {
  'osm-area.viewer': 'osm-area.xodr',
  'osm-area-20261021.viewer': 'osm-area-20261021.xodr',
  'osm-area-20261030-certified.viewer': 'osm-area-20261030-certified.xodr',
  'strogino-smoke-certified.viewer': 'strogino-smoke-certified.xodr',
  strogino_modified_viewer: 'strogino_modified.xodr',
};

/**
 * The CARLA OpenDRIVE of a map listed above; undefined for every other map,
 * whose OpenDRIVE the backend already has (and refuses from the editor).
 */
export async function fetchCarlaOnlyXodr(
  editorMapName: string
): Promise<string | undefined> {
  if (
    !Object.prototype.hasOwnProperty.call(
      CARLA_XODR_OF_EDITOR_MAP,
      editorMapName
    )
  ) {
    return undefined;
  }
  const file = CARLA_XODR_OF_EDITOR_MAP[editorMapName];
  const response = await fetch(`./${file}`);
  if (!response.ok) {
    throw new Error(`Failed to load runtime OpenDRIVE map: ${file}`);
  }
  const text = await response.text();
  if (!isOpenDrive(text)) {
    throw new Error(`Runtime map is not valid OpenDRIVE: ${file}`);
  }
  return text;
}

let preloadPromise: Promise<void> | null = null;

export function preloadXodrText(fallbackMapName?: string): Promise<void> {
  if (preloadPromise) return preloadPromise;

  preloadPromise = (async () => {
    await initXodrCacheFromIndexedDb();
    if (getCachedXodrContent()) return;

    try {
      const mapName = getStoredXodrName(fallbackMapName);
      const text = await fetchXodrText(mapName);
      setCachedCustomXodrContent(text);
    } catch (error) {
      console.warn('[xodrRepository] map preload failed', error);
    }
  })();

  return preloadPromise;
}

export { CARLA_MAPS, normalizeMapName };

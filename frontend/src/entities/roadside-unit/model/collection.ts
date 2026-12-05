import { removeByIndex, updateById } from '@/shared/utils/entityCollection';
import type { RSU } from './types';

export function removeRsuAtIndex(rsus: RSU[], index: number): RSU[] {
  return removeByIndex(rsus, index);
}

export function updateRsu(rsus: RSU[], id: string, patch: Partial<RSU>): RSU[] {
  return updateById(rsus, id, patch);
}

/** The first `rsu_N` no RSU is named; RSU names reach the simulator
 * configs, so they must be unique. */
export function freeRsuName(rsus: readonly Pick<RSU, 'name'>[]): string {
  const taken = new Set(rsus.map((rsu) => rsu.name));
  let n = 1;
  while (taken.has(`rsu_${n}`)) n += 1;
  return `rsu_${n}`;
}

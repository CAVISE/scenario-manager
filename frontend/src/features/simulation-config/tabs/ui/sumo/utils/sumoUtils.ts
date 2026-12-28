import type { SumoConfig } from '../types/sumoTypes';

export const createDefaultVType = (
  index: number
): SumoConfig['vtypes'][number] => ({
  id: `vType_${index}`,
  minGap: 2.0,
  tau: 0.4,
  vClass: 'passenger',
  carFollowModel: 'IDMM',
  speedFactor: 'normc(1.00,0.00)',
});

/** The net file the SUMO config of a map refers to. */
export const getNetFilePath = (map: string): string => {
  const name = map
    .trim()
    .replace(/^.*[/\\]/, '')
    .replace(/\.net\.xml$/i, '')
    .replace(/\.xodr$/i, '');
  return `./${name || 'Town03'}.net.xml`;
};

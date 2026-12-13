import { describe, expect, it } from 'vitest';
import { defaultSimConfig } from '@scenario-export';
import { fromScenarioContent, toScenarioContent } from '../scenarioContent';
import { sampleScene, scenarioContent } from './scenarioContentFixture';

describe('scenario content', () => {
  it('gives back the scene the editor saved', () => {
    const scene = sampleScene();

    const saved = toScenarioContent(
      { ...scene, simConfig: defaultSimConfig },
      null
    );
    const restored = fromScenarioContent(saved);

    expect(saved.format_version).toBe(2);
    expect(saved.settings).toBe(defaultSimConfig);
    expect(restored.cars).toEqual(scene.cars);
    expect(restored.RSUs).toEqual(scene.RSUs);
    expect(restored.buildings).toEqual(scene.buildings);
    expect(restored.pedestrians).toEqual(scene.pedestrians);
    const withoutIds = <T extends { id: string }>(items: T[]) =>
      items.map(({ id, ...item }) => ({ ...item, id: typeof id }));
    expect(withoutIds(restored.points)).toEqual(withoutIds(scene.points));
    expect(withoutIds(restored.lidars)).toEqual(withoutIds(scene.lidars));
  });

  it('stores routes and sensors inside their car', () => {
    const [car] = scenarioContent(sampleScene()).scenario_text;

    expect(car).toMatchObject({
      vehicle: 'car',
      path: [
        {
          id: 'car-1',
          points: [
            { x: 5, y: 6, z: 0 },
            { x: 7, y: 8, z: 0 },
          ],
          lidars: [{ x: 0, y: 0, z: 2, channels: 32 }],
        },
      ],
    });
  });

  it('leaves out empty groups and unknown map offsets', () => {
    const empty = scenarioContent();

    expect(empty.scenario_text).toEqual([]);
    expect('map_offsets' in empty).toBe(false);
    expect(
      toScenarioContent(
        { ...sampleScene(), simConfig: defaultSimConfig },
        {
          x: 1,
          y: -2,
        }
      ).map_offsets
    ).toEqual({ x: 1, y: -2 });
  });

  it('gives objects without an id or with a repeated one a new id', () => {
    const { RSUs } = sampleScene();
    const content = scenarioContent({
      RSUs: [RSUs[0], { ...RSUs[0], name: 'rsu_2' }],
    });

    const restored = fromScenarioContent(content).RSUs;

    expect(restored[0].id).toBe('r-1');
    expect(restored[1].id).not.toBe('r-1');
  });

  it('gives RSUs without a name or with a repeated one a free name', () => {
    const [rsu] = sampleScene().RSUs;
    const content = scenarioContent({
      RSUs: [
        { ...rsu, id: 'a', name: 'rsu_2' },
        { ...rsu, id: 'b', name: '' },
        { ...rsu, id: 'c', name: 'rsu_2' },
      ],
    });

    const names = fromScenarioContent(content).RSUs.map((item) => item.name);

    expect(names).toEqual(['rsu_2', 'rsu_1', 'rsu_3']);
  });
});

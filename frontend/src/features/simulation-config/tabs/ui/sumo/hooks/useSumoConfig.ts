import { useMemo } from 'react';
import { mergeSimConfigWithDefaults } from '@scenario-export';
import { useEditorStore } from '@/store';

export const useSumoConfig = () => {
  const rawSimConfig = useEditorStore((s) => s.simConfig);
  const simConfig = useMemo(
    () => mergeSimConfigWithDefaults(rawSimConfig),
    [rawSimConfig]
  );

  const sumo = simConfig.sumo;
  const updateSimConfigSumo = useEditorStore((s) => s.updateSimConfigSumo);
  const cars = useEditorStore((s) => s.cars);
  const updateCar = useEditorStore((s) => s.updateCar);

  return { simConfig, sumo, cars, updateSimConfigSumo, updateCar };
};

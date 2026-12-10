import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  ensureCarModel,
  getCarModel,
} from '../utils/CarModelUtils';

export function useCarModel() {
  const carModelRef = useRef<THREE.Object3D | null>(null);
  const [modelLoaded, setModelLoaded] = useState(() => Boolean(getCarModel()));

  useEffect(() => {
    let active = true;

    const cachedModel = getCarModel('legacy');
    if (cachedModel) {
      carModelRef.current = cachedModel;
      return () => {
        active = false;
      };
    }

    void ensureCarModel('legacy').then((loaded) => {
      if (!active) return;
      carModelRef.current = getCarModel('legacy');
      setModelLoaded(loaded && Boolean(carModelRef.current));
    });

    return () => {
      active = false;
    };
  }, []);

  return {
    carModelRef,
    modelLoaded,
    ensureModel: ensureCarModel,
    getModel: getCarModel,
  };
}

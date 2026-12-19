import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OBJLoader } from 'three-stdlib';
import { API_URL } from '@/VARS';

export function useCarModel() {
  const carModelRef = useRef<THREE.Object3D | null>(null);
  const loaderRef = useRef(new OBJLoader());
  const [modelLoaded, setModelLoaded] = useState(false);

  useEffect(() => {
    loaderRef.current.load(
      `${API_URL}api/assets/models/Car.obj`,
      (obj) => {
        obj.rotation.x = Math.PI / 2;
        carModelRef.current = obj;
        setModelLoaded(true);
      },
      undefined,
      (err) => console.error('OBJ load error:', err)
    );
  }, []);

  return { carModelRef, modelLoaded };
}

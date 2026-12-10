import * as THREE from 'three';
import { GLTFLoader, OBJLoader } from 'three-stdlib';
import type { CarVisualModel } from '@/entities/vehicle';

export const CAR_MODEL_PATHS: Record<CarVisualModel, string> = {
  legacy: '/Car.obj',
  car2: '/car2.glb',
};

const gltfLoader = new GLTFLoader();
const objLoader = new OBJLoader();
const models = new Map<CarVisualModel, THREE.Object3D>();
const pending = new Map<CarVisualModel, Promise<boolean>>();

export function getCarModel(model: CarVisualModel = 'legacy') {
  return models.get(model) ?? null;
}

export function ensureCarModel(
  model: CarVisualModel = 'legacy'
): Promise<boolean> {
  if (models.has(model)) return Promise.resolve(true);
  const request = pending.get(model);
  if (request) return request;

  const promise = new Promise<boolean>((resolve) => {
    const onError = () => resolve(false);

    if (model === 'car2') {
      gltfLoader.load(
        CAR_MODEL_PATHS.car2,
        (gltf) => {
          gltf.scene.rotation.x = Math.PI / 2;
          models.set(model, gltf.scene);
          resolve(true);
        },
        undefined,
        onError
      );
      return;
    }

    objLoader.load(
      CAR_MODEL_PATHS.legacy,
      (obj) => {
        obj.rotation.x = Math.PI / 2;
        models.set(model, obj);
        resolve(true);
      },
      undefined,
      onError
    );
  });

  pending.set(model, promise);
  void promise.then(() => {
    if (pending.get(model) === promise) pending.delete(model);
  });
  return promise;
}

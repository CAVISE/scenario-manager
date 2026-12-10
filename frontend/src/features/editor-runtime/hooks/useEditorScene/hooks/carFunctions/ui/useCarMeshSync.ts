import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react';
import * as THREE from 'three';
import { useEditorStore } from '@/store';
import type { Car, CarVisualModel } from '@/entities/vehicle';
import { useCarModel } from './useCarModel';
import { useHooks, useEditorRefs } from '@editor/context';
import { applyColor, cloneMaterials } from '../utils/CarUtils';
import { invalidateEditorScene } from '@editor/lib/invalidateEditorScene';

export function useCarMeshSync() {
  const cars = useEditorStore((s) => s.cars);
  const selectedId = useEditorStore((s) =>
    s.selectedIds.length === 1 ? s.selectedIds[0] : undefined
  );
  const { carModelRef, modelLoaded, ensureModel, getModel } = useCarModel();
  const [modelsVersion, setModelsVersion] = useState(0);
  const { sceneRef, carMeshesRef, transformControlsRef, isDraggingRef } =
    useEditorRefs();
  const { updateSceneGraph } = useHooks();
  const lastSyncedCarsRef = useRef<Map<string, Car>>(new Map());

  useEffect(() => {
    let active = true;
    const modelKinds = [
      ...new Set(cars.map((car) => car.visual_model ?? 'legacy')),
    ] as CarVisualModel[];

    void Promise.all(modelKinds.map((model) => ensureModel(model))).then(() => {
      if (active) setModelsVersion((version) => version + 1);
    });

    return () => {
      active = false;
    };
  }, [cars, ensureModel]);

  const syncMeshes = useCallback(() => {
    const scene = sceneRef.current;
    if (!scene || !carModelRef.current) return;

    let structuralChange = false;
    const carsById = new Map(cars.map((car) => [car.id, car]));

    carMeshesRef.current = carMeshesRef.current.filter((wrapper) => {
      const stillExists = carsById.has(wrapper.userData.id);
      if (!stillExists) {
        scene.remove(wrapper);
        lastSyncedCarsRef.current.delete(wrapper.userData.id);
        wrapper.traverse((child) => {
          if ((child as THREE.Mesh).isMesh) {
            const mesh = child as THREE.Mesh;
            mesh.geometry.dispose();
            if (Array.isArray(mesh.material)) {
              mesh.material.forEach((m) => m.dispose());
            } else {
              mesh.material.dispose();
            }
          }
        });
        structuralChange = true;
      }

      return !!stillExists;
    });
    const meshesById = new Map(
      carMeshesRef.current.map((mesh) => [mesh.userData.id as string, mesh])
    );

    cars.forEach((car) => {
      const visualModel = car.visual_model ?? 'legacy';
      let already = meshesById.get(car.id);

      if (
        already &&
        (already.userData.visualModel as CarVisualModel | undefined) !==
          visualModel
      ) {
        if (
          (
            transformControlsRef.current as unknown as {
              object?: THREE.Object3D;
            }
          )?.object === already
        ) {
          transformControlsRef.current?.detach();
        }
        scene.remove(already);
        already.traverse((child) => {
          if ((child as THREE.Mesh).isMesh) {
            const mesh = child as THREE.Mesh;
            mesh.geometry.dispose();
            if (Array.isArray(mesh.material)) {
              mesh.material.forEach((material) => material.dispose());
            } else {
              mesh.material.dispose();
            }
          }
        });
        carMeshesRef.current = carMeshesRef.current.filter(
          (mesh) => mesh !== already
        );
        meshesById.delete(car.id);
        lastSyncedCarsRef.current.delete(car.id);
        already = undefined;
        structuralChange = true;
      }

      if (already) {
        const previousCar = lastSyncedCarsRef.current.get(car.id);
        if (previousCar === car) return;
        lastSyncedCarsRef.current.set(car.id, car);

        const isAttached =
          (
            transformControlsRef.current as unknown as {
              object?: THREE.Object3D;
            }
          )?.object === already;
        const isActivelyDragging = isAttached && isDraggingRef.current;

        if (!isActivelyDragging) {
          already.position.set(car.x, car.y, car.z);
          already.scale.set(car.scale, car.scale, car.scale);
          already.rotation.z = car.rotation ?? 0;
        } else {
          const mode = (
            transformControlsRef.current as unknown as { mode?: string }
          )?.mode;
          if (mode !== 'translate') already.position.set(car.x, car.y, car.z);
          if (mode !== 'rotate') already.rotation.z = car.rotation ?? 0;
          if (mode !== 'scale')
            already.scale.set(car.scale, car.scale, car.scale);
        }

        if (previousCar?.color !== car.color) applyColor(already, car.color);
        return;
      }

      const wrapper = new THREE.Group();
      const modelTemplate = getModel(visualModel);
      if (!modelTemplate) return;

      wrapper.userData = {
        type: 'car',
        id: car.id,
        visualModel,
      };
      wrapper.position.set(car.x, car.y, car.z);
      wrapper.scale.set(car.scale, car.scale, car.scale);
      wrapper.rotation.z = car.rotation ?? 0;

      const modelInstance = modelTemplate.clone(true);
      modelInstance.position.set(0, 0, 0);
      modelInstance.scale.set(1, 1, 1);

      modelInstance.traverse((child) => {
        if ((child as THREE.Mesh).isMesh) {
          child.userData = { type: 'car', id: car.id };
        }
      });

      cloneMaterials(modelInstance);
      applyColor(modelInstance, car.color);

      wrapper.add(modelInstance);
      scene.add(wrapper);
      carMeshesRef.current.push(wrapper as unknown as THREE.Mesh);
      meshesById.set(car.id, wrapper as unknown as THREE.Mesh);
      lastSyncedCarsRef.current.set(car.id, car);
      structuralChange = true;
    });

    if (selectedId) {
      const selectedMesh = meshesById.get(selectedId);
      if (selectedMesh) {
        setTimeout(() => {
          const state = useEditorStore.getState();
          if (
            state.selectedIds.length === 1 &&
            state.selectedIds[0] === selectedId &&
            state.simulationSession?.phase !== 'running'
          ) {
            transformControlsRef.current?.attach(selectedMesh);
          }
        }, 50);
      }
    }
    if (structuralChange) updateSceneGraph();
    invalidateEditorScene();
  }, [
    cars,
    selectedId,
    sceneRef,
    carModelRef,
    getModel,
    carMeshesRef,
    transformControlsRef,
    isDraggingRef,
    updateSceneGraph,
    modelsVersion,
  ]);

  useLayoutEffect(() => {
    syncMeshes();
  }, [cars, selectedId, modelLoaded, modelsVersion, syncMeshes]);
}

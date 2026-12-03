import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { useEditorStore } from '@/store';
import type { SharedMouseContext } from '../types/IMouseEventsTypes';
import { useClickHandler } from './useClickHandler';

const mocks = vi.hoisted(() => ({
  refs: {} as Record<string, unknown>,
  attach: vi.fn(),
  detach: vi.fn(),
  intersect: vi.fn(),
  intersectRoad: vi.fn(),
  intersectPlane: vi.fn(),
}));
vi.mock('@editor/context', () => ({ useEditorRefs: () => mocks.refs }));
let objects: THREE.Object3D[];
const modes = {
  isAddCarModeActive: false,
  isAddPointModeActive: false,
  isAddPedestrianModeActive: false,
  isAddedPoints: false,
};

beforeEach(() => {
  vi.clearAllMocks();
  useEditorStore.setState(useEditorStore.getInitialState(), true);
  const scene = new THREE.Scene();
  objects = [0, 1].map((x) => {
    const id = useEditorStore.getState().addCar(x, 0, 0, 'car', '00ff00');
    const wrapper = new THREE.Group();
    wrapper.userData = { id, type: 'car' };
    scene.add(wrapper);
    return wrapper;
  });
  useEditorStore.getState().clearSelection();
  Object.assign(modes, {
    isAddCarModeActive: false,
    isAddPointModeActive: false,
    isAddPedestrianModeActive: false,
    isAddedPoints: false,
  });
  mocks.refs = {
    sceneRef: { current: scene },
    cameraRef: { current: new THREE.PerspectiveCamera() },
    roadMeshRef: { current: new THREE.Object3D() },
    transformControlsRef: {
      current: { attach: mocks.attach, detach: mocks.detach },
    },
    carMeshesRef: { current: objects },
    routePointMeshesRef: { current: [] },
    rsuMeshesRef: { current: [] },
    pedestrianMeshesRef: { current: [] },
    pickableObjectsRef: { current: objects },
    isDraggingRef: { current: false },
    modeRef: { current: modes },
    currentCarRef: { current: 'car' },
    currentColorRef: { current: '00ff00' },
  };
  mocks.intersect.mockReturnValue([]);
  mocks.intersectRoad.mockReturnValue([]);
  mocks.intersectPlane.mockReturnValue(null);
});

const context = () =>
  ({
    insideEditorCanvas: () => true,
    setMouse: vi.fn(),
    mouse: new THREE.Vector2(),
    raycaster: {
      setFromCamera: vi.fn(),
      intersectObjects: mocks.intersect,
      intersectObject: mocks.intersectRoad,
      ray: { intersectPlane: mocks.intersectPlane },
    },
  }) as unknown as SharedMouseContext;

describe('3D selection', () => {
  it('toggles a complete multi-selection with Shift/Ctrl and detaches the single-object gizmo', () => {
    const { result } = renderHook(() => useClickHandler(context()));
    mocks.intersect.mockReturnValue([{ object: objects[0] }]);
    act(() => result.current(new MouseEvent('click')));
    expect(mocks.intersect).toHaveBeenLastCalledWith(objects, true);
    mocks.intersect.mockReturnValue([{ object: objects[1] }]);
    mocks.attach.mockClear();
    act(() => result.current(new MouseEvent('click', { shiftKey: true })));
    expect(useEditorStore.getState().selectedIds).toEqual(
      objects.map((object) => object.userData.id)
    );
    expect(mocks.attach).not.toHaveBeenCalled();
    act(() => result.current(new MouseEvent('click', { ctrlKey: true })));
    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[0].userData.id,
    ]);
  });

  it('keeps the selected vehicle while clicking to place waypoints', () => {
    useEditorStore
      .getState()
      .selectObjects([{ id: objects[0].userData.id, type: 'car' }]);
    modes.isAddedPoints = true;
    const { result } = renderHook(() => useClickHandler(context()));
    act(() => result.current(new MouseEvent('click')));
    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[0].userData.id,
    ]);
    expect(mocks.detach).not.toHaveBeenCalled();
  });

  it('selects an existing object without leaving pedestrian placement mode', () => {
    modes.isAddPedestrianModeActive = true;
    mocks.intersect.mockReturnValue([{ object: objects[1] }]);
    const { result } = renderHook(() => useClickHandler(context()));

    act(() => result.current(new MouseEvent('click')));

    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[1].userData.id,
    ]);
    expect(modes.isAddPedestrianModeActive).toBe(true);
    expect(mocks.attach).toHaveBeenCalledWith(objects[1]);
  });

  it('does not clear selection from the click emitted after a transform drag', () => {
    useEditorStore
      .getState()
      .selectObjects([{ id: objects[0].userData.id, type: 'car' }]);
    (mocks.refs.isDraggingRef as { current: boolean }).current = true;

    const { result } = renderHook(() => useClickHandler(context()));
    act(() => result.current(new MouseEvent('click')));

    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[0].userData.id,
    ]);
    expect(mocks.detach).not.toHaveBeenCalled();
  });

  it('does not place a vehicle when an imported map has no pickable lane mesh', () => {
    modes.isAddCarModeActive = true;
    mocks.intersectPlane.mockImplementation((_plane, point: THREE.Vector3) => {
      point.set(10, 20, 0);
      return point;
    });
    const { result } = renderHook(() => useClickHandler(context()));

    act(() => result.current(new MouseEvent('click')));

    expect(useEditorStore.getState().cars).toHaveLength(2);
    expect(modes.isAddCarModeActive).toBe(true);
  });

  it('allows inspection during a run without attaching transforms or adding vehicles', () => {
    modes.isAddCarModeActive = true;
    useEditorStore.getState().updateSimulationSession({ phase: 'running' });
    const { result } = renderHook(() => useClickHandler(context()));
    mocks.intersect.mockReturnValue([{ object: objects[1] }]);
    act(() => result.current(new MouseEvent('click')));
    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[1].userData.id,
    ]);
    expect(useEditorStore.getState().cars).toHaveLength(2);
    expect(mocks.attach).not.toHaveBeenCalled();
  });

  it('allows a viewer to inspect without attaching transforms or adding vehicles', () => {
    modes.isAddCarModeActive = true;
    useEditorStore.getState().setViewerMode(true);
    const { result } = renderHook(() => useClickHandler(context()));
    mocks.intersect.mockReturnValue([{ object: objects[1] }]);

    act(() => result.current(new MouseEvent('click')));

    expect(useEditorStore.getState().selectedIds).toEqual([
      objects[1].userData.id,
    ]);
    expect(useEditorStore.getState().cars).toHaveLength(2);
    expect(mocks.attach).not.toHaveBeenCalled();
  });
});

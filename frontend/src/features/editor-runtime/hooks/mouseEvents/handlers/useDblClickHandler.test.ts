import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { useEditorStore } from '@/store';
import type { SharedMouseContext } from '../types/IMouseEventsTypes';
import { useDblClickHandler } from './useDblClickHandler';

const mocks = vi.hoisted(() => ({
  refs: {} as Record<string, unknown>,
  hooks: {} as Record<string, unknown>,
}));

vi.mock('@editor/context', () => ({
  useEditorRefs: () => mocks.refs,
  useHooks: () => mocks.hooks,
}));
vi.mock('@/shared/ui/AppToast', () => ({
  useAppToast: () => ({ info: vi.fn() }),
}));
vi.mock('../utils/useAddModeInactivityTimers', () => ({
  useAddModeInactivityTimers: () => ({
    rsu: { current: { scheduleReset: vi.fn() } },
    pedestrian: { current: { scheduleReset: vi.fn() } },
    waypoint: { current: { scheduleReset: vi.fn() } },
    building: { current: { scheduleReset: vi.fn() } },
  }),
}));

describe('viewer double-click protection', () => {
  beforeEach(() => {
    useEditorStore.setState(useEditorStore.getInitialState(), true);
    mocks.refs = {
      modeRef: { current: { isAddPointModeActive: true } },
    };
    mocks.hooks = {
      buildingModelRef: { current: null },
      updateSceneGraph: vi.fn(),
    };
  });

  it('does not place an RSU when a viewer double-clicks with a stale add mode', () => {
    useEditorStore.getState().setViewerMode(true);
    const setMouse = vi.fn();
    const insideEditorCanvas = vi.fn(() => true);
    const context = {
      insideEditorCanvas,
      setMouse,
      mouse: new THREE.Vector2(),
      raycaster: new THREE.Raycaster(),
    } as SharedMouseContext;
    const { result } = renderHook(() => useDblClickHandler(context));

    act(() => result.current(new MouseEvent('dblclick')));

    expect(useEditorStore.getState().RSUs).toHaveLength(0);
    expect(insideEditorCanvas).not.toHaveBeenCalled();
    expect(setMouse).not.toHaveBeenCalled();
  });
});

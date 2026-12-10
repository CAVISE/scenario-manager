import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import * as THREE from 'three';
import { useCarModel } from '../ui/useCarModel';

const { ensureCarModelMock, getCarModelMock } = vi.hoisted(() => ({
  ensureCarModelMock: vi.fn(),
  getCarModelMock: vi.fn(),
}));

vi.mock('../utils/CarModelUtils', () => ({
  ensureCarModel: ensureCarModelMock,
  getCarModel: getCarModelMock,
}));

describe('useCarModel', () => {
  let mockScene: THREE.Group;

  beforeEach(() => {
    mockScene = new THREE.Group();
    getCarModelMock.mockReset();
    getCarModelMock.mockReturnValue(null);
    ensureCarModelMock.mockReset();
    ensureCarModelMock.mockResolvedValue(false);
  });

  it('loads the shared GLB model and exposes it after loading', async () => {
    ensureCarModelMock.mockImplementation(async () => {
      getCarModelMock.mockReturnValue(mockScene);
      return true;
    });

    const { result } = renderHook(() => useCarModel());

    await waitFor(() => {
      expect(result.current.modelLoaded).toBe(true);
    });

    expect(result.current.carModelRef.current).toBe(mockScene);
    expect(ensureCarModelMock).toHaveBeenCalledTimes(1);
  });

  it('does not reload an already cached model', async () => {
    getCarModelMock.mockReturnValue(mockScene);

    const { result, rerender } = renderHook(() => useCarModel());
    rerender();

    await waitFor(() => {
      expect(result.current.modelLoaded).toBe(true);
    });

    expect(result.current.carModelRef.current).toBe(mockScene);
    expect(ensureCarModelMock).not.toHaveBeenCalled();
  });

  it('keeps the model unavailable when loading fails', async () => {
    const { result } = renderHook(() => useCarModel());

    await waitFor(() => {
      expect(ensureCarModelMock).toHaveBeenCalledTimes(1);
    });

    expect(result.current.carModelRef.current).toBeNull();
    expect(result.current.modelLoaded).toBe(false);
  });

  it('returns null before the shared model is loaded', () => {
    ensureCarModelMock.mockReturnValue(new Promise<boolean>(() => {}));

    const { result } = renderHook(() => useCarModel());

    expect(result.current.carModelRef.current).toBeNull();
    expect(result.current.modelLoaded).toBe(false);
  });
});

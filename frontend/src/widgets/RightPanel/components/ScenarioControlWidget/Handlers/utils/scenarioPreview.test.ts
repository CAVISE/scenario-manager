import { beforeEach, describe, expect, it, vi } from 'vitest';
import { capturePreview, setCanvasReference } from './scenarioPreview';

describe('capturePreview', () => {
  beforeEach(() => {
    setCanvasReference(null);
    vi.restoreAllMocks();
  });

  it('returns null when no canvas is registered', () => {
    expect(capturePreview()).toBeNull();
  });

  it('captures a data URL from the registered canvas each time', () => {
    const canvas = document.createElement('canvas');
    canvas.toDataURL = vi
      .fn()
      .mockReturnValueOnce('data:image/png;base64,BEFORE')
      .mockReturnValueOnce('data:image/png;base64,AFTER');
    setCanvasReference(canvas);

    expect(capturePreview()).toBe('data:image/png;base64,BEFORE');
    expect(capturePreview()).toBe('data:image/png;base64,AFTER');
  });

  it('encodes a large canvas at full size when it cannot be downscaled', () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1920;
    canvas.height = 1080;
    canvas.toDataURL = vi.fn(() => 'data:image/png;base64,FULL_RES');
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    setCanvasReference(canvas);

    expect(capturePreview()).toBe('data:image/png;base64,FULL_RES');
  });

  it('returns null and warns when the capture fails', () => {
    const canvas = document.createElement('canvas');
    canvas.toDataURL = vi.fn(() => {
      throw new Error('Canvas tainted');
    });
    setCanvasReference(canvas);
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});

    expect(capturePreview()).toBeNull();
    expect(warn).toHaveBeenCalledWith(
      'Failed to capture preview:',
      expect.any(Error)
    );
  });

  it('returns null when the canvas gives an empty data URL', () => {
    const canvas = document.createElement('canvas');
    canvas.toDataURL = vi.fn(() => '');
    setCanvasReference(canvas);

    expect(capturePreview()).toBeNull();
  });
});

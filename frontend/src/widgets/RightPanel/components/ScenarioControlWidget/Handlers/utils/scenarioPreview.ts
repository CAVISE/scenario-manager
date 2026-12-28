let canvasRef: HTMLCanvasElement | null = null;

const PREVIEW_MAX_DIMENSION = 400;

function asPreview(value: string): string | null {
  return value || null;
}

export function setCanvasReference(canvas: HTMLCanvasElement | null): void {
  canvasRef = canvas;
}

/** A PNG data URL of the editor canvas, at most 400 px on a side. */
export function capturePreview(): string | null {
  if (!canvasRef) return null;
  try {
    const { width, height } = canvasRef;
    if (width === 0 || height === 0) return null;
    const scale = Math.min(1, PREVIEW_MAX_DIMENSION / Math.max(width, height));
    if (scale >= 1) return asPreview(canvasRef.toDataURL('image/png'));

    const targetWidth = Math.max(1, Math.round(width * scale));
    const targetHeight = Math.max(1, Math.round(height * scale));
    const offscreen = document.createElement('canvas');
    offscreen.width = targetWidth;
    offscreen.height = targetHeight;
    const context = offscreen.getContext('2d');
    if (!context) return asPreview(canvasRef.toDataURL('image/png'));
    context.drawImage(canvasRef, 0, 0, targetWidth, targetHeight);
    return asPreview(offscreen.toDataURL('image/png'));
  } catch (error) {
    console.warn('Failed to capture preview:', error);
    return null;
  }
}

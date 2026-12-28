export {};

declare global {
  interface Window {
    editorModals?: {
      openTelemetry: () => void;
      openMapPicker: () => void;
      selectMap: (mapName: string, onSuccess?: () => void) => void;
    };
  }
}

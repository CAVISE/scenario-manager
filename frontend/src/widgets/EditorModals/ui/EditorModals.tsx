import { useState, useCallback } from 'react';
import { useHooks } from '@editor/context';
import TelemetryModal from '@/shared/ui/TelemetryModal';
import { useEditorStore } from '@/store';
import { useAppToast } from '@/shared/ui/AppToast';
import { MapPickerModal } from './MapPickerModal';
import { useMapSelection } from '../hooks/useMapSelection';
import { useEditorModalActions } from '../hooks/useEditorModalActions';
import { useMapChangeConfirmation } from '../hooks/useMapChangeConfirmation';
import { useMapPickerOpenEvent } from '../hooks/useMapPickerOpenEvent';
import { useInitialMapPickerQuery } from '../hooks/useInitialMapPickerQuery';
import { MapChangeConfirmDialog } from './MapChangeConfirmDialog';
import '../styles/EditorModals.scss';
export default function EditorModals() {
  const [telemetryModalOpen, setTelemetryModalOpen] = useState(false);
  const [mapPickerOpen, setMapPickerOpen] = useState(
    () => new URLSearchParams(window.location.search).get('mapPicker') === '1'
  );
  const [mapPickerError, setMapPickerError] = useState<string | null>(null);
  const [loadingMap, setLoadingMap] = useState<string | null>(null);
  useInitialMapPickerQuery();
  const toast = useAppToast();
  const updateSimConfigCarla = useEditorStore((s) => s.updateSimConfigCarla);
  const setSceneExplicitlyCleared = useEditorStore(
    (s) => s.setSceneExplicitlyCleared
  );
  const setMapLoading = useEditorStore((s) => s.setMapLoading);
  const markScenarioClean = useEditorStore((s) => s.markScenarioClean);
  const updateScenario = useEditorStore((s) => s.updateScenario);
  const { loadFile, cancelMapLoad } = useHooks();
  const { handleSelectMap, invalidate: invalidateMapSelection } =
    useMapSelection({
      loadFile,
      updateSimConfigCarla,
      updateScenario,
      setSceneExplicitlyCleared,
      setMapLoading,
      markScenarioClean,
      toastSuccess: toast.success,
      setMapPickerOpen,
      setMapPickerError,
      setLoadingMap,
      cancelMapLoad,
    });
  const { pendingMap, requestMapChange, cancelMapChange, discardAndChangeMap } =
    useMapChangeConfirmation({ selectMap: handleSelectMap });
  const openMapPicker = useCallback(() => {
    invalidateMapSelection();
    setLoadingMap(null);
    setMapPickerError(null);
    setMapPickerOpen(true);
  }, [invalidateMapSelection]);
  useMapPickerOpenEvent(openMapPicker);
  useEditorModalActions({
    setTelemetryOpen: setTelemetryModalOpen,
    setMapPickerOpen,
    selectMap: requestMapChange,
  });
  return (
    <>
      <TelemetryModal
        open={telemetryModalOpen}
        onClose={() => setTelemetryModalOpen(false)}
      />
      <MapPickerModal
        open={mapPickerOpen}
        error={mapPickerError}
        loadingMap={loadingMap}
        onClose={() => setMapPickerOpen(false)}
        onSelectMap={(mapName) => void requestMapChange(mapName)}
      />
      <MapChangeConfirmDialog
        mapName={pendingMap}
        onCancel={cancelMapChange}
        onDiscard={discardAndChangeMap}
      />
    </>
  );
}

import type * as THREE from 'three';
import { useTransformMode } from '@editor/hooks/useEditorEngine/useTransformMode';
import { useEditorRefs } from '@editor/context';
import { useEditorStore } from '@/store';
import { applyCameraPreset } from '../model/cameraPresets';
import { invalidateEditorScene } from '@editor/lib/invalidateEditorScene';
import type { EditorTransformControlsProps } from '../types/EditorTransformControlsTypes';
import { EditorObjectActions } from './EditorObjectActions';
import { AddObjectMenu } from './AddObjectMenu';
import { TransformModeGroup } from './TransformModeGroup';
import { ViewControls } from './ViewControls';

export const EditorTransformControls = ({
  readOnly = false,
  viewerMode = false,
}: EditorTransformControlsProps) => {
  const { transformControlsRef, threeRef } = useEditorRefs();
  const { transformMode, handleSetMode } =
    useTransformMode(transformControlsRef);
  const selectedIds = useEditorStore((state) => state.selectedIds);
  const selectedCar = useEditorStore(
    (state) =>
      state.selectedIds.length === 1 &&
      state.cars.some((car) => car.id === state.selectedIds[0])
  );
  const canTransform = !readOnly && selectedIds.length === 1;

  const applyView = (preset: 'top' | 'isometric' | 'focus') => {
    const three = threeRef.current;
    if (!three) return;
    const focusedObject = (
      three.transformControls as unknown as { object?: THREE.Object3D }
    ).object;
    applyCameraPreset(preset, three.camera, three.controls, focusedObject);
    invalidateEditorScene();
  };

  return (
    <div className="editor-transform-tools" data-testid="transform-controls">
      {!viewerMode && (
        <>
          <TransformModeGroup
            selectedCount={selectedIds.length}
            canTransform={canTransform}
            transformMode={transformMode}
            onModeChange={handleSetMode}
          />
          <span className="editor-tools-divider" />
          <EditorObjectActions readOnly={readOnly} />
          <span className="editor-tools-divider" />
        </>
      )}

      <ViewControls
        selectedCount={selectedIds.length}
        onApplyView={applyView}
      />

      {!viewerMode && (
        <>
          <span className="editor-tools-divider" />
          <AddObjectMenu readOnly={readOnly} selectedCar={selectedCar} />
        </>
      )}
    </div>
  );
};

import AttackConfigModal from '@/features/attack-config';
import ErrorLogModal from '@/features/error-log';
import UploadScenariosModal from '@/features/scenario-upload';
import SimConfigModal from '@/features/simulation-config';

interface EditorToolbarDialogsProps {
  readOnly: boolean;
  uploadModalOpen: boolean;
  simConfigOpen: boolean;
  attackConfigOpen: boolean;
  errorLogOpen: boolean;
  onCloseUpload: () => void;
  onCloseSimConfig: () => void;
  onCloseAttackConfig: () => void;
  onCloseErrorLog: () => void;
}

export function EditorToolbarDialogs({
  readOnly,
  uploadModalOpen,
  simConfigOpen,
  attackConfigOpen,
  errorLogOpen,
  onCloseUpload,
  onCloseSimConfig,
  onCloseAttackConfig,
  onCloseErrorLog,
}: EditorToolbarDialogsProps) {
  return (
    <>
      <UploadScenariosModal
        open={uploadModalOpen && !readOnly}
        onClose={onCloseUpload}
      />
      <SimConfigModal
        open={simConfigOpen && !readOnly}
        onClose={onCloseSimConfig}
      />
      <AttackConfigModal
        open={attackConfigOpen && !readOnly}
        onClose={onCloseAttackConfig}
      />
      <ErrorLogModal open={errorLogOpen} onClose={onCloseErrorLog} />
    </>
  );
}

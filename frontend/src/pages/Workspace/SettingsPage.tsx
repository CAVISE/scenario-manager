import { useState } from 'react';
import { MenuItem, Select } from '@mui/material';
import { useWorkspacePreferences } from '@/store/ui/useWorkspacePreferences';
import SimConfigModal from '@/features/simulation-config';
import { useEditorStore } from '@/store';
import { EditorPreferencesCard } from './components/EditorPreferencesCard';
import { ChangePasswordCard } from './components/ChangePasswordCard';
import { WorkspacePageHeading } from './components/WorkspacePageHeading';
import { CaviseIcon } from '@/shared/ui/Iconography';

export default function SettingsPage() {
  const preferences = useWorkspacePreferences();
  const [simulationOpen, setSimulationOpen] = useState(false);
  const scenarioName = useEditorStore((state) => state.Scenario.name);
  const running = useEditorStore(
    (state) => state.simulationSession.phase === 'running'
  );
  return (
    <section className="workspace-settings-page">
      <WorkspacePageHeading
        icon="settings"
        variant="settings"
        kicker="PREFERENCES"
        title="Settings"
        description="Preferences are saved on this device."
      />
      <div className="workspace-settings-grid">
        <div className="workspace-settings-column">
          <div className="workspace-settings-card workspace-settings-card--appearance">
            <div className="workspace-settings-card__heading">
              <span
                className="workspace-settings-card__icon"
                aria-hidden="true"
              >
                <CaviseIcon name="appearance" size="md" />
              </span>
              <div>
                <h2>Appearance</h2>
                <p className="workspace-settings-card__hint">
                  Choose how the workspace looks on this device.
                </p>
              </div>
            </div>
            <div className="workspace-setting">
              <span id="workspace-theme-label">Theme</span>
              <Select
                labelId="workspace-theme-label"
                size="small"
                className="workspace-theme-select"
                value={preferences.theme}
                onChange={(event) =>
                  preferences.update({
                    theme: event.target.value as typeof preferences.theme,
                  })
                }
                MenuProps={{
                  slotProps: {
                    paper: { className: 'workspace-settings-menu' },
                  },
                }}
              >
                <MenuItem value="light">Light</MenuItem>
                <MenuItem value="dark">Dark</MenuItem>
                <MenuItem value="system">System</MenuItem>
              </Select>
            </div>
          </div>
          <EditorPreferencesCard />
        </div>
        <div className="workspace-settings-column">
          <ChangePasswordCard />
          <div className="workspace-settings-card workspace-settings-card--scenario">
            <div className="workspace-settings-card__heading">
              <span
                className="workspace-settings-card__icon"
                aria-hidden="true"
              >
                <CaviseIcon name="scenarios" size="md" />
              </span>
              <div>
                <h2>Current scenario</h2>
                <p className="workspace-settings-card__hint">
                  {scenarioName || 'Untitled scenario'}
                </p>
              </div>
            </div>
            <button
              type="button"
              className="workspace-button workspace-button--secondary workspace-button--compact"
              disabled={running}
              onClick={() => setSimulationOpen(true)}
            >
              <CaviseIcon name="appearance" size="sm" />
              Simulation parameters
            </button>
            <p className="workspace-count">
              Scenario parameters are saved with the scenario before each run.
            </p>
          </div>
        </div>
      </div>
      <SimConfigModal
        open={simulationOpen && !running}
        onClose={() => setSimulationOpen(false)}
      />
    </section>
  );
}

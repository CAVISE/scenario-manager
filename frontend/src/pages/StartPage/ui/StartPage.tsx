import { Link } from 'react-router-dom';
import { useScenarioManager } from '../hooks/useScenarioManager';
import { useWorkspacePreferences } from '@/store/ui/useWorkspacePreferences';
import { ScenarioCards } from '../../Workspace/ScenarioCards';
import { WorkspaceDashboard } from '@/widgets/WorkspaceDashboard';
import { useAuth } from '@/features/auth';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspacePageHeading } from '../../Workspace/components/WorkspacePageHeading';
import './StartPage.scss';

export default function StartPage() {
  const { user } = useAuth();
  const manager = useScenarioManager();
  const canEdit = user.role !== 'viewer';
  const recentIds = useWorkspacePreferences((state) => state.recentScenarioIds);
  const recent = [...manager.scenarios]
    .sort((a, b) => {
      const left = recentIds.indexOf(a.scenario_id),
        right = recentIds.indexOf(b.scenario_id);
      if (left !== -1 || right !== -1)
        return (
          (left === -1 ? Infinity : left) - (right === -1 ? Infinity : right)
        );
      return b.id - a.id;
    })
    .slice(0, 5);
  return (
    <section className="dashboard-page">
      <WorkspacePageHeading
        icon="dashboard"
        variant="workspace"
        title="Dashboard"
        description="Continue your work or start a new simulation scenario."
      >
        {canEdit && (
          <button
            className="workspace-button workspace-button--primary workspace-button--default dashboard-create"
            type="button"
            onClick={manager.handleCreateNew}
          >
            <CaviseIcon name="add" size="sm" />
            Create scenario
          </button>
        )}
      </WorkspacePageHeading>
      <WorkspaceDashboard
        scenarioName={manager.scenario.name}
        scenariosCount={manager.scenarios.length}
        scenariosLoading={manager.isLoading}
      />
      <nav className="dashboard-shortcuts" aria-label="Scenario shortcuts">
        <Link to="/scenarios">
          <CaviseIcon name="scenarios" size="md" />
          Browse scenarios
        </Link>
        {canEdit && (
          <Link to="/editor?mapPicker=1">
            <CaviseIcon name="map" size="md" />
            Choose a map
          </Link>
        )}
      </nav>
      <div className="workspace-section-heading">
        <div>
          <h2>Recent scenarios</h2>
          <p>Your most recently opened scenes.</p>
        </div>
        <Link to="/scenarios">
          Open library <CaviseIcon name="arrowForward" size="sm" />
        </Link>
      </div>
      <ScenarioCards
        items={recent}
        currentId={manager.scenario.id}
        onOpen={manager.handleOpen}
        onCreate={canEdit ? manager.handleCreateNew : undefined}
        isLoading={manager.isLoading}
        error={manager.error}
        onRetry={manager.refetch}
      />
    </section>
  );
}

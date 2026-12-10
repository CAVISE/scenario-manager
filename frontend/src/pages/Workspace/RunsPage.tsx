import { Link } from 'react-router-dom';
import { useAppToast } from '@/shared/ui/AppToast';
import { useAuth } from '@/features/auth';
import { useSimulationRuns } from '@/features/simulation-runs';
import type { SimulationRun } from '@/features/simulation-runs';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspaceEmptyState } from '@/shared/ui/WorkspaceEmptyState';
import { RunCard } from './components/RunCard';
import { WorkspacePageHeading } from './components/WorkspacePageHeading';
import './styles/RunsPage.scss';

export default function RunsPage() {
  const { user } = useAuth();
  const {
    runs,
    error,
    isLoading,
    isRefreshing,
    refresh,
    cancel,
    cancellingRunId,
  } = useSimulationRuns();
  const toast = useAppToast();
  const inProgress = runs.filter((run) =>
    ['queued', 'running', 'stopping'].includes(run.status)
  );
  const stopOrCancel = async (run: SimulationRun) => {
    try {
      const response = await cancel(run.run_id);
      toast.success(
        response.status === 'stopping'
          ? 'Simulation is stopping after the current step.'
          : 'Queued simulation cancelled.'
      );
    } catch {
      toast.error('Could not update this simulation. Please try again.');
    }
  };

  return (
    <section className="workspace-runs">
      <WorkspacePageHeading
        icon="simulation"
        variant="research"
        kicker="SIMULATION ACTIVITY"
        title="Runs"
        description="Monitor CARLA capacity, queued work and completed simulations."
      >
        <button
          type="button"
          className="workspace-button workspace-button--secondary workspace-button--compact workspace-refresh"
          onClick={() => void refresh()}
          disabled={isRefreshing}
        >
          <CaviseIcon name="refresh" size="sm" />
          {isRefreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </WorkspacePageHeading>
      <div className="workspace-run-summary" aria-label="Run summary">
        <div className="workspace-run-summary__metric workspace-run-summary__metric--active">
          <span className="workspace-run-summary__icon" aria-hidden="true">
            <CaviseIcon name="play" size="sm" />
          </span>
          <strong>{inProgress.length}</strong>
          <span>In progress</span>
        </div>
        <div className="workspace-run-summary__metric workspace-run-summary__metric--queued">
          <span className="workspace-run-summary__icon" aria-hidden="true">
            <CaviseIcon name="clock" size="sm" />
          </span>
          <strong>
            {runs.filter((run) => run.status === 'queued').length}
          </strong>
          <span>Queued</span>
        </div>
        <div className="workspace-run-summary__metric workspace-run-summary__metric--completed">
          <span className="workspace-run-summary__icon" aria-hidden="true">
            <CaviseIcon name="check" size="sm" />
          </span>
          <strong>
            {runs.filter((run) => run.status === 'finished').length}
          </strong>
          <span>Completed</span>
        </div>
      </div>
      {isLoading ? (
        <WorkspaceEmptyState
          icon="simulation"
          status="loading"
          title="Loading simulation runs…"
          description="Checking the current CARLA queue…"
        />
      ) : error ? (
        <WorkspaceEmptyState
          icon="results"
          status="error"
          title="Could not load simulation runs"
          description="The backend may be restarting. Refresh to try again."
          action={
            <button
              type="button"
              className="workspace-button workspace-button--secondary workspace-button--compact"
              onClick={() => void refresh()}
            >
              Try again
            </button>
          }
        />
      ) : !runs.length ? (
        <WorkspaceEmptyState
          icon="simulation"
          title="No simulation runs yet"
          description="Open a scenario in the editor to create the first run."
          action={
            <Link
              className="workspace-button workspace-button--primary workspace-button--default workspace-empty__action"
              to="/editor"
            >
              Open editor
            </Link>
          }
        />
      ) : (
        <div className="workspace-run-list">
          {runs.map((run) => (
            <RunCard
              key={run.run_id}
              run={run}
              isCancelling={cancellingRunId === run.run_id}
              onStopOrCancel={(selectedRun) => void stopOrCancel(selectedRun)}
              canControl={user.role !== 'viewer'}
            />
          ))}
        </div>
      )}
    </section>
  );
}

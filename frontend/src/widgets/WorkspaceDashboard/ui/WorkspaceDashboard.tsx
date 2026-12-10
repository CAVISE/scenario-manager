import { useState } from 'react';
import {
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api } from '@/api/client';
import { useSimulationRuns } from '@/features/simulation-runs';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspaceButton } from '@/shared/ui/WorkspaceButton';
import './WorkspaceDashboard.scss';

type HealthResponse = { status: string; db?: string };
interface WorkspaceDashboardProps {
  scenarioName: string;
  scenariosCount: number;
  scenariosLoading: boolean;
}
const isInProgress = (status: string) =>
  status === 'queued' || status === 'running' || status === 'stopping';

export function WorkspaceDashboard({
  scenarioName,
  scenariosCount,
  scenariosLoading,
}: WorkspaceDashboardProps) {
  const [servicesOpen, setServicesOpen] = useState(false);
  const {
    runs,
    isLoading: runsLoading,
    error: runsError,
  } = useSimulationRuns();
  const health = useQuery({
    queryKey: ['workspace-health'],
    queryFn: () => api.get('health').json<HealthResponse>(),
    retry: false,
    refetchInterval: 30_000,
  });
  const activeRun = runs.find((run) => isInProgress(run.status));
  const latestCompletedRun = runs.find((run) => run.status === 'finished');
  const apiOnline = health.isSuccess && health.data.status === 'ok';
  const dbOnline = health.isSuccess && health.data.db === 'connected';
  const servicesOnline = apiOnline && dbOnline;
  const servicesLabel = health.isLoading
    ? 'Checking services…'
    : servicesOnline
      ? 'API and database online'
      : 'Service check unavailable';
  const runLabel = runsLoading
    ? 'Checking queue…'
    : runsError
      ? 'Queue unavailable'
      : activeRun
        ? activeRun.status === 'queued'
          ? 'Run queued'
          : activeRun.status === 'stopping'
            ? 'Run stopping'
            : 'Simulation running'
        : 'No active runs';

  return (
    <>
      <section className="dashboard-overview" aria-label="Workspace overview">
        <article className="dashboard-draft">
          <div className="dashboard-draft__heading">
            <span className="dashboard-draft__icon" aria-hidden="true">
              <CaviseIcon name="workspace" size="md" />
            </span>
            <span>Current draft</span>
            <span className="dashboard-draft__badge">Workspace</span>
          </div>
          <h2>{scenarioName || 'Untitled scenario'}</h2>
          <p>
            Open your scene to review objects, routes and simulation settings.
          </p>
          <div className="dashboard-draft__footer">
            <Link
              to="/editor"
              className="workspace-button workspace-button--primary workspace-button--default dashboard-draft__open"
              data-testid="open-editor"
            >
              Open editor <CaviseIcon name="arrowForward" size="sm" />
            </Link>
            <Link to="/scenarios" className="dashboard-draft__library">
              {scenariosLoading
                ? 'Loading library…'
                : `${scenariosCount} saved scenario${scenariosCount === 1 ? '' : 's'}`}
            </Link>
          </div>
        </article>
        <section className="dashboard-activity" aria-label="Workspace activity">
          <h2>Workspace activity</h2>
          <button
            type="button"
            className="dashboard-activity__row"
            onClick={() => setServicesOpen(true)}
            aria-haspopup="dialog"
            aria-label="Services: view status"
          >
            <CaviseIcon name="data" size="md" />
            <span className="dashboard-activity__copy">
              <strong>Services</strong>
              <span>
                <i
                  className={`dashboard-status-dot${servicesOnline ? ' is-online' : ''}`}
                  aria-hidden="true"
                />
                {servicesLabel}
              </span>
            </span>
            <CaviseIcon name="arrowForward" size="sm" />
          </button>
          <Link to="/runs" className="dashboard-activity__row">
            <CaviseIcon name="simulation" size="md" />
            <span className="dashboard-activity__copy">
              <strong>Simulation runs</strong>
              <span>{runLabel}</span>
            </span>
            <CaviseIcon name="arrowForward" size="sm" />
          </Link>
          <div className="dashboard-activity__footer">
            {latestCompletedRun ? (
              <Link
                to={`/editor?workspace=results&run=${encodeURIComponent(latestCompletedRun.run_id)}`}
              >
                View latest results <CaviseIcon name="arrowForward" size="sm" />
              </Link>
            ) : (
              <Link to="/runs">
                View run history <CaviseIcon name="arrowForward" size="sm" />
              </Link>
            )}
          </div>
        </section>
      </section>
      <Dialog
        open={servicesOpen}
        onClose={() => setServicesOpen(false)}
        aria-labelledby="dashboard-services-title"
        aria-describedby="dashboard-services-description"
        fullWidth
        maxWidth="sm"
        slotProps={{ paper: { className: 'dashboard-services-dialog' } }}
      >
        <DialogTitle id="dashboard-services-title">Service status</DialogTitle>
        <DialogContent>
          <p id="dashboard-services-description">
            Connection checks for this workspace. Updated automatically every 30
            seconds.
          </p>
          <dl className="dashboard-services-list" aria-live="polite">
            <div>
              <dt>Application API</dt>
              <dd>
                {health.isLoading
                  ? 'Checking…'
                  : apiOnline
                    ? 'Responding'
                    : 'Not confirmed'}
              </dd>
            </div>
            <div>
              <dt>Database</dt>
              <dd>
                {health.isLoading
                  ? 'Checking…'
                  : dbOnline
                    ? 'Connected'
                    : 'Not confirmed'}
              </dd>
            </div>
          </dl>
          {health.isError && (
            <p role="alert">
              Could not confirm service health. Try refreshing the status.
            </p>
          )}
          <p>This check does not verify CARLA availability.</p>
          <p>
            {health.dataUpdatedAt
              ? `Last successful check: ${new Date(health.dataUpdatedAt).toLocaleTimeString()}`
              : 'No successful check yet.'}
          </p>
        </DialogContent>
        <DialogActions>
          <WorkspaceButton
            variant="secondary"
            size="compact"
            icon="refresh"
            onClick={() => void health.refetch()}
            disabled={health.isFetching}
            loading={health.isFetching}
            loadingLabel="Checking…"
          >
            Refresh status
          </WorkspaceButton>
          <WorkspaceButton
            variant="ghost"
            size="compact"
            onClick={() => setServicesOpen(false)}
          >
            Close
          </WorkspaceButton>
        </DialogActions>
      </Dialog>
    </>
  );
}

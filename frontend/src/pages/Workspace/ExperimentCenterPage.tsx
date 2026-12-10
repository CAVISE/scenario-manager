import { Link } from 'react-router-dom';
import { useSimulationRuns } from '@/features/simulation-runs';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspaceEmptyState } from '@/shared/ui/WorkspaceEmptyState';
import { WorkspacePageHeading } from './components/WorkspacePageHeading';

const displayName = (
  scenarioName?: string | null,
  scenarioId?: string | null
) => scenarioName || scenarioId || 'Untitled scenario';

export default function ExperimentCenterPage() {
  const { runs, isLoading, error, refresh } = useSimulationRuns();
  const groups = runs.reduce<
    Map<
      string,
      { name: string; total: number; completed: number; active: number }
    >
  >((result, run) => {
    const key = run.scenario_id || run.scenario_name || run.run_id;
    const current = result.get(key) ?? {
      name: displayName(run.scenario_name, run.scenario_id),
      total: 0,
      completed: 0,
      active: 0,
    };
    current.total += 1;
    current.completed += run.status === 'finished' ? 1 : 0;
    current.active +=
      run.status === 'queued' ||
      run.status === 'running' ||
      run.status === 'stopping'
        ? 1
        : 0;
    result.set(key, current);
    return result;
  }, new Map());

  return (
    <section className="workspace-research-page workspace-research-page--experiments">
      <WorkspacePageHeading
        icon="experiments"
        variant="research"
        kicker="RESEARCH MANAGEMENT"
        title="Experiments"
        description="Review batches of simulation evidence before the full parameter-sweep workflow is added."
      >
        <Link className="workspace-primary" to="/editor">
          Open editor
        </Link>
      </WorkspacePageHeading>

      <div className="workspace-research-intro">
        <CaviseIcon name="experiments" size="xl" />
        <div>
          <strong>Experiment Center is taking shape</strong>
          <p>
            Today, runs are grouped by their source scenario. Dedicated
            experiment versions, parameter sweeps and seed sets will be
            persisted in the next backend layer.
          </p>
        </div>
      </div>

      {isLoading ? (
        <WorkspaceEmptyState
          icon="experiments"
          status="loading"
          title="Loading run groups…"
          description="Collecting current simulation history…"
        />
      ) : error ? (
        <WorkspaceEmptyState
          icon="experiments"
          status="error"
          title="Could not load simulation groups"
          description="The backend may still be starting."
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
      ) : !groups.size ? (
        <WorkspaceEmptyState
          icon="experiments"
          title="No run groups yet"
          description="Launch a scenario to create the first unit of research evidence."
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
        <div className="workspace-experiment-list">
          {[...groups.values()].map((group) => (
            <article className="workspace-experiment-card" key={group.name}>
              <div>
                <span className="workspace-kicker">SCENARIO RUN GROUP</span>
                <h2>{group.name}</h2>
                <p>
                  {group.total} run{group.total === 1 ? '' : 's'} recorded
                </p>
              </div>
              <dl>
                <div>
                  <dt>Completed</dt>
                  <dd>{group.completed}</dd>
                </div>
                <div>
                  <dt>In progress</dt>
                  <dd>{group.active}</dd>
                </div>
              </dl>
              <Link className="workspace-secondary" to="/runs">
                View runs
              </Link>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

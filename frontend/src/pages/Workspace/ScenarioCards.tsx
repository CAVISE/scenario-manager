import { getApiErrorMessageSync } from '@/api/errors';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspaceEmptyState } from '@/shared/ui/WorkspaceEmptyState';
import type { ScenarioCardsProps } from './types/WorkspaceTypes';

export function ScenarioCards({
  items,
  filtered = false,
  onClearFilter,
  onOpen,
  onCreate,
  isLoading,
  error,
  currentId,
  onRetry,
}: ScenarioCardsProps) {
  if (isLoading)
    return (
      <WorkspaceEmptyState
        icon="scenarios"
        status="loading"
        title="Loading scenarios…"
        description="Preparing your scenario library…"
      />
    );
  if (error)
    return (
      <WorkspaceEmptyState
        icon="scenarios"
        status="error"
        title="Could not load scenarios"
        description={getApiErrorMessageSync(
          error,
          'The scenario service is unavailable.'
        )}
        action={
          <button
            type="button"
            className="workspace-button workspace-button--secondary workspace-button--compact"
            onClick={onRetry}
          >
            Try again
          </button>
        }
      />
    );
  if (!items.length)
    return (
      <WorkspaceEmptyState
        icon="scenarios"
        title={
          filtered ? 'No matching scenarios' : 'Your scenario library is empty'
        }
        description={
          filtered
            ? 'Try another name or clear the search to see all scenarios.'
            : 'Create a scenario to add vehicles, roadside units and routes.'
        }
        action={
          filtered && onClearFilter ? (
            <button
              type="button"
              className="workspace-button workspace-button--secondary workspace-button--compact"
              onClick={onClearFilter}
            >
              Clear search
            </button>
          ) : !filtered && onCreate ? (
            <button
              type="button"
              className="workspace-button workspace-button--primary workspace-button--default"
              onClick={onCreate}
            >
              Create scenario
            </button>
          ) : undefined
        }
      />
    );
  return (
    <ul className="workspace-scenario-list">
      {items.map((item) => {
        const preview =
          item.preview &&
          (/^(data:image\/|https?:\/\/|\/)/.test(item.preview)
            ? item.preview
            : `data:image/png;base64,${item.preview}`);
        return (
          <li key={item.scenario_id}>
            <button
              type="button"
              className="workspace-scenario-card"
              onClick={() => onOpen(item)}
            >
              {preview ? (
                <img
                  src={preview}
                  alt=""
                  width={64}
                  height={44}
                  loading="lazy"
                />
              ) : (
                <span className="workspace-map-placeholder" aria-hidden="true">
                  <CaviseIcon name="map" size="lg" />
                </span>
              )}
              <span className="workspace-scenario-copy">
                <strong>{item.name || 'Untitled scenario'}</strong>
                <small>{item.annotation || 'V2X scenario'}</small>
              </span>
              {currentId === item.scenario_id && (
                <span className="workspace-badge">Current</span>
              )}
              <span className="workspace-open-label">
                Open <CaviseIcon name="arrowForward" size="sm" />
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useScenarioManager } from '../StartPage/hooks/useScenarioManager';
import { ScenarioCards } from './ScenarioCards';
import { useAuth } from '@/features/auth';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspacePageHeading } from './components/WorkspacePageHeading';

export default function ScenariosPage() {
  const { user } = useAuth();
  const manager = useScenarioManager();
  const canEdit = user.role !== 'viewer';
  const [params, setParams] = useSearchParams();
  const query = params.get('q') ?? '';
  const sort = params.get('sort') === 'name' ? 'name' : 'newest';
  const updateFilter = (key: string, value: string) => {
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace: true }
    );
  };
  const items = useMemo(
    () =>
      manager.scenarios
        .filter((item) =>
          `${item.name} ${item.annotation ?? ''}`
            .toLowerCase()
            .includes(query.toLowerCase())
        )
        .sort((a, b) =>
          sort === 'name' ? a.name.localeCompare(b.name) : b.id - a.id
        ),
    [manager.scenarios, query, sort]
  );
  return (
    <section>
      <WorkspacePageHeading
        icon="scenarios"
        variant="management"
        kicker="SCENARIO LIBRARY"
        title="Scenarios"
        description="Open a saved scenario or start a new one."
      >
        {canEdit && (
          <button
            type="button"
            className="workspace-button workspace-button--primary workspace-button--default"
            onClick={manager.handleCreateNew}
          >
            <CaviseIcon name="add" size="sm" />
            Create scenario
          </button>
        )}
      </WorkspacePageHeading>
      <div className="workspace-list-tools">
        <div className="workspace-search-field">
          <CaviseIcon name="search" size="sm" />
          <input
            type="search"
            name="scenario-search"
            autoComplete="off"
            spellCheck={false}
            aria-label="Search scenarios"
            placeholder="Search scenarios…"
            value={query}
            onChange={(event) => updateFilter('q', event.target.value)}
          />
        </div>
        <label>
          <span className="workspace-sort-label">
            <CaviseIcon name="sort" size="sm" />
            Sort by
          </span>{' '}
          <select
            name="scenario-sort"
            value={sort}
            onChange={(event) => updateFilter('sort', event.target.value)}
          >
            <option value="newest">Newest created</option>
            <option value="name">Name</option>
          </select>
        </label>
      </div>
      {!manager.isLoading && !manager.isError && (
        <p className="workspace-count" role="status" aria-live="polite">
          {items.length} scenarios{query ? ` matching “${query}”` : ''}
        </p>
      )}
      <ScenarioCards
        items={items}
        filtered={Boolean(query)}
        onClearFilter={() => updateFilter('q', '')}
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

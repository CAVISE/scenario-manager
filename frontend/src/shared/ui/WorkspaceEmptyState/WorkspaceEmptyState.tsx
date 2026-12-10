import type { ReactNode } from 'react';
import { CaviseIcon, type CaviseIconName } from '../Iconography';

export interface WorkspaceEmptyStateProps {
  icon: CaviseIconName;
  title: ReactNode;
  description: ReactNode;
  action?: ReactNode;
  status?: 'loading' | 'error' | 'empty';
}

export function WorkspaceEmptyState({
  icon,
  title,
  description,
  action,
  status = 'empty',
}: WorkspaceEmptyStateProps) {
  return (
    <div
      className={`workspace-empty workspace-empty--${status} workspace-empty--${icon}`}
      role={status === 'error' ? 'alert' : 'status'}
    >
      <span className="workspace-empty__icon" aria-hidden="true">
        <CaviseIcon name={icon} size="xl" />
      </span>
      <strong>{title}</strong>
      <p>{description}</p>
      {action && <div className="workspace-empty__actions">{action}</div>}
    </div>
  );
}

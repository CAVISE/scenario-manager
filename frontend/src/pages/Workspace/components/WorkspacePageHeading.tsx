import type { ReactNode } from 'react';
import { CaviseIcon, type CaviseIconName } from '@/shared/ui/Iconography';

type WorkspacePageHeadingProps = {
  icon: CaviseIconName;
  variant?:
    'workspace' | 'management' | 'research' | 'settings' | 'engineering';
  kicker?: string;
  title: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
};

export function WorkspacePageHeading({
  icon,
  variant = 'workspace',
  kicker,
  title,
  description,
  children,
}: WorkspacePageHeadingProps) {
  return (
    <div
      className={`workspace-page-heading workspace-page-heading--${variant}`}
    >
      <div className="workspace-page-heading__main">
        <span className="workspace-page-heading__icon" aria-hidden="true">
          <CaviseIcon name={icon} size="lg" />
        </span>
        <div className="workspace-page-heading__copy">
          {kicker && <span className="workspace-kicker">{kicker}</span>}
          <h1>{title}</h1>
          {description && <p>{description}</p>}
        </div>
      </div>
      {children && (
        <div className="workspace-page-heading__actions">{children}</div>
      )}
    </div>
  );
}

import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { CaviseIcon, type CaviseIconName } from '../Iconography';

export type WorkspaceButtonVariant =
  'primary' | 'secondary' | 'outline' | 'ghost' | 'danger';
export type WorkspaceButtonSize = 'compact' | 'default' | 'large';

export interface WorkspaceButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: WorkspaceButtonVariant;
  size?: WorkspaceButtonSize;
  icon?: CaviseIconName;
  loading?: boolean;
  loadingLabel?: string;
  children: ReactNode;
}

export function WorkspaceButton({
  variant = 'secondary',
  size = 'default',
  icon,
  loading = false,
  loadingLabel = 'Loading…',
  className,
  children,
  disabled,
  ...props
}: WorkspaceButtonProps) {
  const classes = [
    'workspace-button',
    `workspace-button--${variant}`,
    `workspace-button--${size}`,
    loading ? 'workspace-button--loading' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <button
      {...props}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
    >
      {icon && !loading && <CaviseIcon name={icon} size="sm" />}
      {loading && (
        <span className="workspace-button__spinner" aria-hidden="true" />
      )}
      <span>{loading ? loadingLabel : children}</span>
    </button>
  );
}

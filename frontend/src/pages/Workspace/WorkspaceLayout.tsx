import { NavLink, Outlet, Link } from 'react-router-dom';
import { useState } from 'react';
import { useEditorStore } from '@/store';
import { useSimulationSocket } from '@editor/hooks/useApiHooks/useSimulationSocket';
import { useAuth } from '@/features/auth';
import { HexLogo } from '@/shared/ui/HexLogo';
import { CaviseIcon } from '@/shared/ui/Iconography';
import './Workspace.scss';

export default function WorkspaceLayout() {
  const [navigationCollapsed, setNavigationCollapsed] = useState(false);
  useSimulationSocket();
  const { user, logout } = useAuth();
  const name = useEditorStore((state) => state.Scenario.name);
  const roleLabel =
    user.role === 'admin'
      ? 'Administrator'
      : user.role === 'operator'
        ? 'Operator'
        : 'Viewer';
  return (
    <div
      className={`workspace-shell${navigationCollapsed ? ' workspace-shell--collapsed' : ''}`}
    >
      <a className="workspace-skip-link" href="#workspace-main">
        Skip to content
      </a>
      <header className="workspace-topbar">
        <Link
          to="/"
          className="workspace-brand"
          aria-label="CAVISE Scenario Manager"
        >
          <span className="workspace-brand__mark" aria-hidden="true">
            <HexLogo />
          </span>
          <span className="workspace-brand__copy">
            <strong>CAVISE</strong>
            <small>Scenario Manager</small>
          </span>
        </Link>
        <div className="workspace-topbar-actions">
          <Link to="/editor" className="workspace-current">
            <span className="workspace-current__glyph" aria-hidden="true">
              <CaviseIcon name="scenarios" size="sm" />
            </span>
            <span className="workspace-current__details">
              <span className="workspace-current__label">Scenario</span>
              <strong>{name || 'Untitled scenario'}</strong>
            </span>
            <span className="workspace-current__action">
              Open editor <CaviseIcon name="arrowForward" size="sm" />
            </span>
          </Link>
          {user.authentication_enabled ? (
            <details className="workspace-account">
              <summary>
                <span className="workspace-account__avatar" aria-hidden="true">
                  {user.login.slice(0, 1).toUpperCase()}
                </span>
                <span className="workspace-account__identity">
                  <strong>{user.login}</strong>
                  <small>{roleLabel}</small>
                </span>
                <CaviseIcon
                  name="chevronDown"
                  size="sm"
                  className="workspace-account__chevron"
                />
              </summary>
              <div className="workspace-account__menu">
                <span className="workspace-account__menu-label">
                  Signed in as {user.login}
                </span>
                <button type="button" onClick={() => void logout()}>
                  Sign out <CaviseIcon name="signOut" size="sm" />
                </button>
              </div>
            </details>
          ) : (
            <span className="workspace-account workspace-account--development">
              <span className="workspace-account__identity">
                <strong>Development access</strong>
                <small>Authentication is disabled</small>
              </span>
            </span>
          )}
        </div>
      </header>
      <aside className="workspace-sidebar">
        <button
          className="workspace-navigation-toggle"
          type="button"
          aria-label={
            navigationCollapsed ? 'Expand navigation' : 'Collapse navigation'
          }
          aria-expanded={!navigationCollapsed}
          onClick={() => setNavigationCollapsed((value) => !value)}
        >
          <CaviseIcon name="menu" size="md" />
          <span>Workspace</span>
        </button>
        <nav aria-label="Main navigation">
          <div className="workspace-nav-group workspace-nav-group--overview">
            <NavLink to="/" end title="Dashboard">
              <CaviseIcon name="dashboard" size="md" />
              Dashboard
            </NavLink>
          </div>
          <div className="workspace-nav-group">
            <p className="workspace-nav-group__title">Scenarios</p>
            <NavLink to="/scenarios" title="Scenarios">
              <CaviseIcon name="scenarios" size="md" />
              Scenarios
            </NavLink>
          </div>
          <div className="workspace-nav-group">
            <p className="workspace-nav-group__title">Simulation</p>
            <NavLink to="/experiments" title="Experiments">
              <CaviseIcon name="experiments" size="md" />
              Experiments
            </NavLink>
            <NavLink to="/runs" title="Runs">
              <CaviseIcon name="simulation" size="md" />
              Runs
            </NavLink>
            <NavLink to="/replay" title="Replay">
              <CaviseIcon name="replay" size="md" />
              Replay
            </NavLink>
          </div>
          <div className="workspace-nav-group">
            <p className="workspace-nav-group__title">Account &amp; access</p>
            {user.role === 'admin' && (
              <NavLink to="/users" title="Users">
                <CaviseIcon name="users" size="md" />
                Users
              </NavLink>
            )}
            <NavLink to="/settings" title="Settings">
              <CaviseIcon name="settings" size="md" />
              Settings
            </NavLink>
          </div>
        </nav>
        <div className="workspace-sidebar-footer">
          <span>RESEARCH WORKSPACE</span>
          <strong>Urban V2X resilience</strong>
          <small>Scenario · Run · Evidence</small>
        </div>
      </aside>
      <div
        className="workspace-content"
        id="workspace-main"
        tabIndex={-1}
        role="region"
        aria-label="Workspace content"
      >
        <Outlet />
      </div>
    </div>
  );
}

import { Tabs, Tab } from '@mui/material';
import { NavLink } from 'react-router-dom';
import type { ReactElement } from 'react';
import type {
  EditorNavigationProps,
  EditorTab,
} from '../types/EditorNavigationTypes';
import { HexLogo } from '@/shared/ui/HexLogo';
import { CaviseIcon } from '@/shared/ui/Iconography';
import '../styles/EditorNavigationStyles.scss';
const tabs: Array<{
  id: EditorTab;
  label: string;
  hint: string;
  icon: ReactElement;
}> = [
  {
    id: 'edit',
    label: 'Edit',
    hint: 'Scene and properties',
    icon: <CaviseIcon name="workspace" size="lg" />,
  },
  {
    id: 'simulation',
    label: 'Simulation',
    hint: 'Run and monitor',
    icon: <CaviseIcon name="play" size="lg" />,
  },
  {
    id: 'results',
    label: 'Results',
    hint: 'Completed runs',
    icon: <CaviseIcon name="results" size="lg" />,
  },
];

export function EditorNavigation({
  activeTab,
  onTabChange,
}: EditorNavigationProps) {
  return (
    <aside className="editor-navigation" aria-label="Editor workspace">
      <div className="editor-navigation-inner">
        <div className="editor-navigation-brand">
          <HexLogo />
          <span className="editor-navigation-brand-name">
            CAVISE
            <small>Scenario Manager</small>
          </span>
        </div>
        <Tabs
          className="editor-navigation-tabs"
          aria-label="Workspace views"
          orientation="vertical"
          value={activeTab}
          onChange={(_, value: EditorTab) => onTabChange(value)}
          selectionFollowsFocus
        >
          {tabs.map((tab) => (
            <Tab
              key={tab.id}
              id={`editor-tab-${tab.id}`}
              className="editor-navigation-tab"
              value={tab.id}
              label={tab.label}
              icon={tab.icon}
              aria-controls="editor-workspace-panel"
              title={tab.hint}
            />
          ))}
        </Tabs>
        <div className="editor-navigation-footer">
          <NavLink
            to="/"
            aria-label="Home"
            title="Home"
            end
            className={({ isActive }) =>
              `editor-navigation-footer-link${isActive ? ' active' : ''}`
            }
          >
            <span className="editor-navigation-footer-icon" aria-hidden="true">
              <CaviseIcon name="home" size="md" />
            </span>
            <span>Home</span>
          </NavLink>
          <NavLink
            to="/scenarios"
            aria-label="Scenarios"
            title="Scenarios"
            className={({ isActive }) =>
              `editor-navigation-footer-link${isActive ? ' active' : ''}`
            }
          >
            <span className="editor-navigation-footer-icon" aria-hidden="true">
              <CaviseIcon name="scenarios" size="md" />
            </span>
            <span>Scenarios</span>
          </NavLink>
          <NavLink
            to="/settings"
            aria-label="Settings"
            title="Settings"
            className={({ isActive }) =>
              `editor-navigation-footer-link${isActive ? ' active' : ''}`
            }
          >
            <span className="editor-navigation-footer-icon" aria-hidden="true">
              <CaviseIcon name="settings" size="md" />
            </span>
            <span>Settings</span>
          </NavLink>
        </div>
      </div>
    </aside>
  );
}

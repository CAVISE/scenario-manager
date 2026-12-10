import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { HTTPError } from 'ky';
import { listUsers } from '@/api/users';
import { getApiErrorMessage } from '@/api/errors';
import { queryClient } from '@/api/queryClient';
import { useAuth } from '@/features/auth';
import {
  UserActionDialog,
  type UserAction,
} from './components/UserActionDialog';
import { WorkspacePageHeading } from './components/WorkspacePageHeading';
import { CaviseIcon } from '@/shared/ui/Iconography';
import './styles/UserManagement.scss';

export default function UsersPage() {
  const { user } = useAuth();
  const [action, setAction] = useState<UserAction | null>(null);
  const [message, setMessage] = useState('');
  const allowed = user.role === 'admin';
  useEffect(() => {
    if (!message) return;
    const timeout = window.setTimeout(() => setMessage(''), 5000);
    return () => window.clearTimeout(timeout);
  }, [message]);
  const users = useQuery({
    queryKey: ['users', user.login],
    enabled: allowed,
    gcTime: 0,
    queryFn: async () => {
      try {
        return await listUsers();
      } catch (err) {
        if (err instanceof HTTPError && err.response.status === 401) {
          void queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
        }
        throw new Error(
          await getApiErrorMessage(
            err,
            'Unable to load users. Please try again.'
          )
        );
      }
    },
    retry: false,
  });
  if (!allowed)
    return (
      <section>
        <h1>Users</h1>
        <p role="alert">Only administrators can manage users.</p>
      </section>
    );
  const activeAdmins =
    users.data?.filter((entry) => entry.is_admin && entry.is_active).length ??
    0;
  const roleLabel = (role: string) =>
    role === 'admin'
      ? 'Administrator'
      : role === 'operator'
        ? 'Operator'
        : 'Viewer';
  return (
    <section>
      <WorkspacePageHeading
        icon="users"
        variant="management"
        kicker="ACCESS CONTROL"
        title="Users"
        description="Manage workspace access and account security."
      >
        <button
          type="button"
          className="workspace-button workspace-button--primary workspace-button--compact"
          onClick={() => {
            setMessage('');
            setAction({ kind: 'create' });
          }}
        >
          <CaviseIcon name="add" size="sm" />
          Create user
        </button>
      </WorkspacePageHeading>
      {!user.authentication_enabled && (
        <p className="user-management-notice">
          Authentication is disabled. Account changes will apply when
          authentication is enabled.
        </p>
      )}
      {message && (
        <div className="user-management-notice-wrap">
          <p className="user-management-notice" role="status">
            {message}
          </p>
          <button
            type="button"
            className="user-management-notice-close"
            onClick={() => setMessage('')}
            aria-label="Dismiss notification"
          >
            <CaviseIcon name="close" size="sm" />
          </button>
        </div>
      )}
      <div className="workspace-settings-card user-management-card">
        <div className="workspace-section-heading">
          <h2>Workspace accounts</h2>
          <button
            type="button"
            className="workspace-button workspace-button--secondary workspace-button--compact"
            disabled={users.isFetching}
            onClick={() => void users.refetch()}
          >
            <CaviseIcon name="refresh" size="sm" />
            {users.isFetching ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>
        {users.isPending && <p role="status">Loading users…</p>}
        {users.isError && (
          <p className="user-management-error" role="alert">
            {users.error.message} Use Refresh to try again.
          </p>
        )}
        {users.data && !users.isError && (
          <div
            className="user-management-table-scroll"
            role="region"
            aria-label="Workspace accounts"
            tabIndex={0}
          >
            <table className="user-management-table">
              <caption>
                {users.data.length} workspace accounts. Update access,
                passwords, and availability from one place.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Login</th>
                  <th scope="col">Access</th>
                  <th scope="col">Status</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.data.map((entry) => {
                  const self =
                    user.authentication_enabled && entry.login === user.login;
                  const lastAdmin =
                    entry.is_admin && entry.is_active && activeAdmins <= 1;
                  return (
                    <tr key={entry.id}>
                      <th scope="row">
                        {entry.login}
                        {self && <small> (you)</small>}
                      </th>
                      <td>
                        <span className="user-management-role">
                          <CaviseIcon
                            name={
                              entry.role === 'admin'
                                ? 'security'
                                : entry.role === 'operator'
                                  ? 'account'
                                  : 'visibility'
                            }
                            size="sm"
                          />
                          {roleLabel(entry.role)}
                        </span>
                      </td>
                      <td>
                        <span
                          className={`user-management-status${entry.is_active ? '' : ' user-management-status--disabled'}`}
                        >
                          <CaviseIcon
                            name={entry.is_active ? 'check' : 'pause'}
                            size="xs"
                          />
                          {entry.is_active ? 'Active' : 'Disabled'}
                        </span>
                      </td>
                      <td>
                        <div className="user-management-actions">
                          <button
                            type="button"
                            className="workspace-button workspace-button--secondary workspace-button--compact"
                            onClick={() => {
                              setMessage('');
                              setAction({
                                kind: 'edit',
                                user: entry,
                                isSelf: self,
                                keepAdmin: lastAdmin,
                              });
                            }}
                            aria-label={`Edit ${entry.login}`}
                          >
                            Edit
                          </button>
                          <details className="user-management-more">
                            <summary
                              aria-label={`More actions for ${entry.login}`}
                            >
                              <CaviseIcon name="more" size="sm" />
                            </summary>
                            <div className="user-management-more__menu">
                              <button
                                type="button"
                                onClick={() => {
                                  setMessage('');
                                  setAction({ kind: 'reset', user: entry });
                                }}
                              >
                                Reset password
                              </button>
                              <button
                                type="button"
                                disabled={self || lastAdmin}
                                title={
                                  self
                                    ? 'You cannot disable your own account here.'
                                    : lastAdmin
                                      ? 'The last active administrator cannot be disabled.'
                                      : undefined
                                }
                                onClick={() => {
                                  setMessage('');
                                  setAction({ kind: 'status', user: entry });
                                }}
                              >
                                {entry.is_active
                                  ? 'Disable user'
                                  : 'Enable user'}
                              </button>
                            </div>
                          </details>
                        </div>
                        {(self || lastAdmin) && (
                          <small className="user-management-hint">
                            {lastAdmin
                              ? 'Last active administrator'
                              : 'Your current account'}
                          </small>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {users.data.length === 0 && (
              <p>No users yet. Create the first account to get started.</p>
            )}
          </div>
        )}
      </div>
      {action && (
        <UserActionDialog
          action={action}
          onClose={() => setAction(null)}
          onSuccess={(text, sessionChanged) => {
            setAction(null);
            setMessage(text);
            if (sessionChanged) {
              void queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
            } else {
              void users.refetch();
            }
          }}
        />
      )}
    </section>
  );
}

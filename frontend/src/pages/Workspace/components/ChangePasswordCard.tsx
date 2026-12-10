import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { HTTPError } from 'ky';
import { changePassword } from '@/api/users';
import { getApiErrorMessage } from '@/api/errors';
import { queryClient } from '@/api/queryClient';
import { useAuth } from '@/features/auth';
import { CaviseIcon } from '@/shared/ui/Iconography';
import { WorkspaceButton } from '@/shared/ui/WorkspaceButton';
import { hasValidPasswordLength } from './passwordValidation';
import '../styles/UserManagement.scss';

export function ChangePasswordCard() {
  const { user } = useAuth();
  const [current, setCurrent] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [showCurrent, setShowCurrent] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const mutation = useMutation({
    mutationFn: async () => {
      try {
        await changePassword(current, password);
      } catch (err) {
        if (err instanceof HTTPError && err.response.status === 401) {
          void queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
        }
        throw new Error(
          await getApiErrorMessage(
            err,
            'Unable to change password. Please try again.'
          )
        );
      }
    },
    onSuccess: () => {
      setCurrent('');
      setPassword('');
      setConfirmation('');
      setSaved(true);
    },
    onError: (err) => setError(err.message),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (mutation.isPending) return;
    setSaved(false);
    if (!hasValidPasswordLength(current, 1)) {
      setError('Current password must contain 1–256 characters.');
      return;
    }
    if (!hasValidPasswordLength(password, 12)) {
      setError('New password must contain 12–256 characters.');
      return;
    }
    if (password !== confirmation) {
      setError('Passwords do not match.');
      return;
    }
    setError('');
    mutation.mutate();
  }

  return (
    <div className="workspace-settings-card workspace-settings-card--security">
      <div className="workspace-settings-card__heading">
        <span className="workspace-settings-card__icon" aria-hidden="true">
          <CaviseIcon name="security" size="md" />
        </span>
        <div>
          <h2>Account security</h2>
          <p className="workspace-settings-card__hint">
            {user.authentication_enabled
              ? `Change the password for ${user.login}. Use 12–256 characters.`
              : 'Password changes are unavailable while authentication is disabled.'}
          </p>
        </div>
      </div>
      {user.authentication_enabled && (
        <form
          className="user-management-form user-management-password"
          onSubmit={submit}
          onChange={() => setSaved(false)}
        >
          <PasswordField
            label="Current password"
            name="current-password"
            value={current}
            visible={showCurrent}
            autoComplete="current-password"
            onChange={setCurrent}
            onToggle={() => setShowCurrent((visible) => !visible)}
          />
          <PasswordField
            label="New password"
            name="new-password"
            value={password}
            visible={showPassword}
            autoComplete="new-password"
            onChange={setPassword}
            onToggle={() => setShowPassword((visible) => !visible)}
          />
          <PasswordField
            label="Confirm new password"
            name="new-password-confirmation"
            value={confirmation}
            visible={showConfirmation}
            autoComplete="new-password"
            onChange={setConfirmation}
            onToggle={() => setShowConfirmation((visible) => !visible)}
          />
          {error && (
            <p className="user-management-error" role="alert">
              {error}
            </p>
          )}
          {saved && <p role="status">Password changed.</p>}
          <WorkspaceButton
            type="submit"
            variant="primary"
            size="compact"
            loading={mutation.isPending}
            loadingLabel="Saving…"
          >
            Change password
          </WorkspaceButton>
        </form>
      )}
    </div>
  );
}

function PasswordField({
  label,
  name,
  value,
  visible,
  autoComplete,
  onChange,
  onToggle,
}: {
  label: string;
  name: string;
  value: string;
  visible: boolean;
  autoComplete: 'current-password' | 'new-password';
  onChange: (value: string) => void;
  onToggle: () => void;
}) {
  const toggleLabel = visible
    ? `Hide ${label.toLowerCase()}`
    : `Show ${label.toLowerCase()}`;

  return (
    <label>
      {label}
      <span className="user-management-password-field">
        <input
          aria-label={label}
          name={name}
          required
          type={visible ? 'text' : 'password'}
          autoComplete={autoComplete}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="button"
          className="user-management-password-toggle"
          title={toggleLabel}
          aria-pressed={visible}
          onClick={onToggle}
        >
          <CaviseIcon
            name={visible ? 'visibilityOff' : 'visibility'}
            size="sm"
          />
          <span className="workspace-visually-hidden">{toggleLabel}</span>
        </button>
      </span>
    </label>
  );
}

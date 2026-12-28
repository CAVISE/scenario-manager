import { useId, useState } from 'react';
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  List,
  ListItem,
  ListItemText,
} from '@mui/material';
import { useScenarioVersionsQuery } from '@editor/hooks/useApiHooks/useScenarioQueries';

export function ScenarioVersionHistory({
  id,
  revision,
  disabled,
  onClose,
  onOpenVersion,
}: {
  id: string;
  revision?: number;
  disabled: boolean;
  onClose: () => void;
  onOpenVersion: (version: number | 'latest') => Promise<boolean>;
}) {
  const titleId = useId();
  const [offset, setOffset] = useState(0);
  const { data, isPending, isError, refetch } = useScenarioVersionsQuery(
    id,
    offset
  );

  const openVersion = async (version: number | 'latest') => {
    if (await onOpenVersion(version)) onClose();
  };

  return (
    <Dialog
      open
      onClose={onClose}
      aria-labelledby={titleId}
      fullWidth
      maxWidth="sm"
    >
      <DialogTitle id={titleId}>Version history</DialogTitle>
      <DialogContent dividers>
        {isPending && <p role="status">Loading versions…</p>}
        {isError && (
          <Alert
            severity="error"
            action={<Button onClick={() => void refetch()}>Retry</Button>}
          >
            Could not load version history.
          </Alert>
        )}
        {data && (
          <>
            {data.total === 0 && <p>No saved versions.</p>}
            <List disablePadding>
              {data.items.map((version) => (
                <ListItem
                  key={version.id}
                  secondaryAction={
                    <Button
                      disabled={disabled}
                      onClick={() => void openVersion(version.number)}
                      aria-label={`Open version ${version.number}`}
                    >
                      {version.number === revision ? 'Reopen' : 'Open'}
                    </Button>
                  }
                >
                  <ListItemText
                    primary={`Version ${version.number}${version.number === revision ? ' · Open' : ''}${version.number === data.latest_revision ? ' · Latest' : ''}`}
                    secondary={
                      <>
                        {version.author_id === null
                          ? 'Unknown author'
                          : `Author #${version.author_id}`}{' '}
                        ·{' '}
                        <time dateTime={version.created_at}>
                          {new Date(version.created_at).toLocaleString(
                            undefined,
                            {
                              dateStyle: 'medium',
                              timeStyle: 'short',
                            }
                          )}
                        </time>
                      </>
                    }
                  />
                </ListItem>
              ))}
            </List>
            {data.total > data.limit && (
              <>
                <Button
                  disabled={disabled || offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - data.limit))}
                >
                  Newer
                </Button>
                <Button
                  disabled={disabled || offset + data.limit >= data.total}
                  onClick={() => setOffset(offset + data.limit)}
                >
                  Older
                </Button>
              </>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
        <Button disabled={disabled} onClick={() => void openVersion('latest')}>
          Load latest version
        </Button>
      </DialogActions>
    </Dialog>
  );
}

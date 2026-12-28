import { useId, useState } from 'react';
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  List,
  ListItem,
  ListItemText,
  Stack,
} from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { getApiErrorMessage } from '@/api/errors';
import { scenariosApi } from '@/api/scenarios';
import type {
  ScenarioVersionPage,
  ScenarioVersionSummary,
} from '@/api/types/IScenarioTypes';
import { useEditorStore } from '@/store';
import {
  scenarioKeys,
  useScenarioVersionsQuery,
} from '@editor/hooks/useApiHooks/useScenarioQueries';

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

  const queryClient = useQueryClient();
  const [defaultError, setDefaultError] = useState('');
  const setDefault = useMutation({
    mutationFn: (version: ScenarioVersionSummary) =>
      scenariosApi.setDefaultVersion(id, version.number),
    onMutate: () => setDefaultError(''),
    onSuccess: (_, version) => {
      const state = useEditorStore.getState();
      if (
        state.Scenario.id === id &&
        state.Scenario.revision === version.number
      ) {
        // Saves from the default check the open revision, not the latest one.
        state.updateScenario({ latestRevision: undefined });
      }
      queryClient.setQueriesData<ScenarioVersionPage>(
        { queryKey: scenarioKeys.versions(id) },
        (page) => page && { ...page, default_version_id: version.id }
      );
      return queryClient.invalidateQueries({
        queryKey: scenarioKeys.detail(id),
      });
    },
    onError: async (error) => {
      setDefaultError(
        await getApiErrorMessage(error, 'Could not change the default version.')
      );
    },
  });
  const actionsDisabled = disabled || setDefault.isPending;

  const openVersion = async (version: number | 'latest') => {
    if (await onOpenVersion(version)) onClose();
  };

  return (
    <Dialog
      open
      onClose={setDefault.isPending ? undefined : onClose}
      aria-labelledby={titleId}
      fullWidth
      maxWidth="sm"
    >
      <DialogTitle id={titleId}>Version history</DialogTitle>
      <DialogContent dividers>
        <DialogContentText>
          The default opens from the scenario library. Only the scenario owner
          can change it.
        </DialogContentText>
        {isPending && <p role="status">Loading versions…</p>}
        {isError && (
          <Alert
            severity="error"
            action={<Button onClick={() => void refetch()}>Retry</Button>}
          >
            Could not load version history.
          </Alert>
        )}
        {defaultError && <Alert severity="error">{defaultError}</Alert>}
        {data && (
          <>
            {data.total === 0 && <p>No saved versions.</p>}
            <List disablePadding>
              {data.items.map((version) => (
                <ListItem
                  key={version.id}
                  sx={{ flexWrap: 'wrap', columnGap: 1 }}
                >
                  <ListItemText
                    primary={`Version ${version.number}${version.number === revision ? ' · Open' : ''}${version.number === data.latest_revision ? ' · Latest' : ''}${version.id === data.default_version_id ? ' · Default' : ''}`}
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
                  <Stack direction="row" spacing={1}>
                    {version.id !== data.default_version_id && (
                      <Button
                        disabled={actionsDisabled}
                        onClick={() => setDefault.mutate(version)}
                        aria-label={`Set version ${version.number} as default`}
                      >
                        Set as default
                      </Button>
                    )}
                    <Button
                      disabled={actionsDisabled}
                      onClick={() => void openVersion(version.number)}
                      aria-label={`Open version ${version.number}`}
                    >
                      {version.number === revision ? 'Reopen' : 'Open'}
                    </Button>
                  </Stack>
                </ListItem>
              ))}
            </List>
            {data.total > data.limit && (
              <>
                <Button
                  disabled={actionsDisabled || offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - data.limit))}
                >
                  Newer
                </Button>
                <Button
                  disabled={
                    actionsDisabled || offset + data.limit >= data.total
                  }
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
        <Button disabled={setDefault.isPending} onClick={onClose}>
          Close
        </Button>
        <Button
          disabled={actionsDisabled}
          onClick={() => void openVersion('latest')}
        >
          Load latest version
        </Button>
      </DialogActions>
    </Dialog>
  );
}

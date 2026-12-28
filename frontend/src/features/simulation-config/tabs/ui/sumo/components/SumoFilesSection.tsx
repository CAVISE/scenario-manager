import {
  FormControlLabel,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { getNetFilePath } from '../utils/sumoUtils';
import type { SumoFilesSectionProps } from '../types/sumoTypes';

export const SumoFilesSection = ({
  sumo,
  carlaMap,
  onUpdate,
}: SumoFilesSectionProps) => {
  return (
    <>
      <Typography
        variant="subtitle2"
        sx={{
          color: 'text.secondary',
        }}
      >
        Files
      </Typography>
      <Stack direction="row" spacing={2}>
        <TextField
          label="Scenario name"
          size="small"
          fullWidth
          placeholder="scenario"
          value={sumo.scenario_name}
          onChange={(e) => onUpdate({ scenario_name: e.target.value })}
        />
        <TextField
          label="Net file"
          size="small"
          fullWidth
          value={getNetFilePath(carlaMap)}
          helperText="Built by the server from the scenario's map"
          slotProps={{
            input: { readOnly: true },
          }}
        />
      </Stack>
      <FormControlLabel
        control={
          <Switch
            checked={sumo.full_output}
            onChange={(e) => onUpdate({ full_output: e.target.checked })}
          />
        }
        label="Full output (sumo_full_output.xml)"
      />
    </>
  );
};

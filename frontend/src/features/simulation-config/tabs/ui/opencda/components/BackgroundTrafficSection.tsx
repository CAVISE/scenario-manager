import {
  Chip,
  FormControlLabel,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import {
  numInputSlot,
  formatValue,
  getChipColor,
  createNestedUpdate,
  createNumberFieldOnChange,
  parseNumberFromEvent,
} from '../utils/opencdaFieldUtils';
import { SimulationConfig } from '@/store';
import { CaviseIcon } from '@/shared/ui/Iconography';
import type { BackgroundTrafficSectionProps } from '../types/opencdaSectionTypes';

export const BackgroundTrafficSection = ({
  enabled,
  random,
  spawnRange,
  globalSpeedPerc,
  vehicleNum,
  globalDistance,
  osmMode,
  ignoreLightsPerc,
  ignoreSignsPerc,
  ignoreWalkersPerc,
  autoLaneChange,
  onUpdate,
}: BackgroundTrafficSectionProps) => {
  const updateField = <K extends keyof SimulationConfig['opencda']>(
    field: K,
    value: Partial<SimulationConfig['opencda'][K]>
  ) => {
    onUpdate({ [field]: value } as Partial<SimulationConfig['opencda']>);
  };

  const handleSpawnRangeChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
    field: keyof typeof spawnRange
  ) => {
    const val = parseNumberFromEvent(e);
    if (val !== undefined) {
      const stringSpawnRange = Object.fromEntries(
        Object.entries(spawnRange).map(([key, value]) => [key, String(value)])
      ) as Record<string, string>;

      onUpdate(
        createNestedUpdate('bg_spawn_range', stringSpawnRange, {
          [field]: String(val),
        })
      );
    }
  };

  const createNumberField = <K extends keyof SimulationConfig['opencda']>(
    label: string,
    field: K,
    value: number,
    options?: {
      min?: number;
      max?: number;
      step?: number;
      tooltip?: string;
      chip?: boolean;
      chipFormatter?: (val: number) => string;
      formatType?: 'percent' | 'speed' | 'distance' | 'default';
    }
  ) => {
    const formatType = options?.formatType || 'default';
    const formattedValue = options?.chipFormatter
      ? options.chipFormatter(value)
      : formatValue(value, formatType);

    return (
      <Tooltip title={options?.tooltip || ''} arrow placement="top">
        <Stack
          className="sim-config-field--grow"
          direction="row"
          spacing={1}
          sx={{
            alignItems: 'center',
          }}
        >
          <TextField
            label={label}
            type="number"
            size="small"
            fullWidth
            value={value}
            onChange={createNumberFieldOnChange(
              (val) =>
                onUpdate({ [field]: val } as Partial<
                  SimulationConfig['opencda']
                >),
              options?.min,
              options?.max
            )}
            slotProps={{
              htmlInput: {
                ...numInputSlot.input,
                min: options?.min,
                max: options?.max,
                step: options?.step || 1,
              },
            }}
          />
          {options?.chip && (
            <Chip
              label={formattedValue}
              size="small"
              color={getChipColor(value, options?.min, options?.max)}
              className="sim-config-chip--50"
            />
          )}
        </Stack>
      </Tooltip>
    );
  };

  const createSpawnRangeField = (
    label: string,
    field: keyof typeof spawnRange,
    value: number
  ) => (
    <TextField
      label={label}
      type="number"
      size="small"
      fullWidth
      value={value}
      onChange={(e) => handleSpawnRangeChange(e, field)}
      slotProps={{
        htmlInput: numInputSlot.input,
      }}
    />
  );

  const isSpawnRangeValid =
    spawnRange.x_min < spawnRange.x_max &&
    spawnRange.y_min < spawnRange.y_max &&
    spawnRange.x_step > 0 &&
    spawnRange.y_step > 0;

  return (
    <Stack spacing={1.5}>
      <Typography
        variant="subtitle2"
        sx={{
          color: 'text.secondary',
        }}
      >
        Background CARLA traffic
      </Typography>

      <FormControlLabel
        control={
          <Switch
            checked={enabled}
            onChange={(e) =>
              updateField('enable_background_traffic', e.target.checked)
            }
          />
        }
        label={
          <Stack
            direction="row"
            spacing={1}
            sx={{
              alignItems: 'center',
            }}
          >
            <span>Enable background traffic</span>
            <Chip
              label={enabled ? 'Active' : 'Disabled'}
              size="small"
              color={enabled ? 'success' : 'default'}
            />
          </Stack>
        }
      />

      {enabled && (
        <Stack spacing={2}>
          <Typography
            variant="caption"
            sx={{
              color: 'text.secondary',
            }}
          >
            Spawn settings
          </Typography>

          <FormControlLabel
            control={
              <Switch
                checked={random}
                onChange={(e) =>
                  updateField('bg_traffic_random', e.target.checked)
                }
              />
            }
            label={
              <Stack
                direction="row"
                spacing={1}
                sx={{
                  alignItems: 'center',
                }}
              >
                <span>Random spawn</span>
                <Chip
                  label={random ? 'On' : 'Off'}
                  size="small"
                  color={random ? 'warning' : 'default'}
                />
              </Stack>
            }
          />

          <Typography
            variant="caption"
            sx={{
              color: 'text.secondary',
            }}
          >
            Spawn range [x_min, x_max, y_min, y_max, x_step, y_step]
          </Typography>

          {!isSpawnRangeValid && (
            <Typography variant="caption" color="error">
              ⚠️ Invalid spawn range: ensure x_min &lt; x_max, y_min &lt; y_max,
              and steps &gt; 0
            </Typography>
          )}

          <Stack direction="row" spacing={2}>
            {createSpawnRangeField('X min', 'x_min', spawnRange.x_min)}
            {createSpawnRangeField('X max', 'x_max', spawnRange.x_max)}
          </Stack>

          <Stack direction="row" spacing={2}>
            {createSpawnRangeField('Y min', 'y_min', spawnRange.y_min)}
            {createSpawnRangeField('Y max', 'y_max', spawnRange.y_max)}
          </Stack>

          <Stack direction="row" spacing={2}>
            {createSpawnRangeField('X step', 'x_step', spawnRange.x_step)}
            {createSpawnRangeField('Y step', 'y_step', spawnRange.y_step)}
          </Stack>

          <Typography
            className="sim-config-section-label"
            variant="caption"
            sx={{
              color: 'text.secondary',
            }}
          >
            Traffic parameters
          </Typography>

          <Stack direction="row" spacing={2}>
            {createNumberField(
              'Speed % (−100=2x)',
              'global_speed_perc',
              globalSpeedPerc,
              {
                min: -100,
                tooltip: 'Speed percentage (-100 = 2x speed)',
                chip: true,
                formatType: 'speed',
              }
            )}
            {createNumberField('Vehicles', 'bg_vehicle_num', vehicleNum, {
              min: 0,
              tooltip: 'Number of background vehicles',
              chip: true,
            })}
          </Stack>

          <Stack direction="row" spacing={2}>
            {createNumberField(
              'Global distance (m)',
              'bg_global_distance',
              globalDistance,
              {
                min: 0,
                tooltip: 'Global distance for traffic flow',
                chip: true,
                formatType: 'distance',
              }
            )}
            <FormControlLabel
              control={
                <Switch
                  checked={osmMode}
                  onChange={(e) =>
                    updateField('bg_set_osm_mode', e.target.checked)
                  }
                />
              }
              label={
                <Stack
                  direction="row"
                  spacing={1}
                  sx={{
                    alignItems: 'center',
                  }}
                >
                  <span>OSM mode</span>
                  <Chip
                    label={osmMode ? 'On' : 'Off'}
                    size="small"
                    color={osmMode ? 'info' : 'default'}
                  />
                </Stack>
              }
            />
          </Stack>

          <Typography
            className="sim-config-section-label"
            variant="caption"
            sx={{
              color: 'text.secondary',
            }}
          >
            Behavior
          </Typography>

          <Stack direction="row" spacing={2}>
            {createNumberField(
              'Ignore lights %',
              'ignore_lights_percentage',
              ignoreLightsPerc,
              {
                min: 0,
                max: 100,
                tooltip: 'Percentage of vehicles ignoring traffic lights',
                chip: true,
                formatType: 'percent',
              }
            )}
            {createNumberField(
              'Ignore signs %',
              'bg_ignore_signs_percentage',
              ignoreSignsPerc,
              {
                min: 0,
                max: 100,
                tooltip: 'Percentage of vehicles ignoring traffic signs',
                chip: true,
                formatType: 'percent',
              }
            )}
          </Stack>

          <Stack
            direction="row"
            spacing={2}
            sx={{
              alignItems: 'center',
            }}
          >
            {createNumberField(
              'Ignore walkers %',
              'bg_ignore_walkers_percentage',
              ignoreWalkersPerc,
              {
                min: 0,
                max: 100,
                tooltip: 'Percentage of vehicles ignoring pedestrians',
                chip: true,
                formatType: 'percent',
              }
            )}
            <FormControlLabel
              control={
                <Switch
                  checked={autoLaneChange}
                  onChange={(e) =>
                    updateField('auto_lane_change', e.target.checked)
                  }
                />
              }
              label={
                <Stack
                  direction="row"
                  spacing={1}
                  sx={{
                    alignItems: 'center',
                  }}
                >
                  <span>Auto lane change</span>
                  <Chip
                    label={autoLaneChange ? 'On' : 'Off'}
                    size="small"
                    color={autoLaneChange ? 'primary' : 'default'}
                  />
                </Stack>
              }
            />
          </Stack>

          <Typography
            className="sim-config-summary"
            variant="caption"
            sx={{
              color: 'text.secondary',
            }}
          >
            Background traffic: {vehicleNum} vehicles • Random:{' '}
            <span className="sim-config-summary__status">
              <CaviseIcon name={random ? 'check' : 'close'} size="xs" />
              {random ? 'On' : 'Off'}
            </span>{' '}
            • OSM:{' '}
            <span className="sim-config-summary__status">
              <CaviseIcon name={osmMode ? 'check' : 'close'} size="xs" />
              {osmMode ? 'On' : 'Off'}
            </span>{' '}
            • Auto lane:{' '}
            <span className="sim-config-summary__status">
              <CaviseIcon name={autoLaneChange ? 'check' : 'close'} size="xs" />
              {autoLaneChange ? 'On' : 'Off'}
            </span>{' '}
            • Speed: {globalSpeedPerc === -100 ? '2x' : `${globalSpeedPerc}%`}
          </Typography>
        </Stack>
      )}
    </Stack>
  );
};

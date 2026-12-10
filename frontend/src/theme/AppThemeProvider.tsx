import { createTheme, ThemeProvider } from '@mui/material/styles';
import useMediaQuery from '@mui/material/useMediaQuery';
import { useEffect, useMemo } from 'react';
import { useWorkspacePreferences } from '@/store/ui/useWorkspacePreferences';
import type { AppThemeProviderProps } from './types/themeTypes';
import './styles/MuiOverrides.scss';

export function AppThemeProvider({ children }: AppThemeProviderProps) {
  const preference = useWorkspacePreferences((state) => state.theme);
  const systemDark = useMediaQuery('(prefers-color-scheme: dark)');
  const mode =
    preference === 'system' ? (systemDark ? 'dark' : 'light') : preference;
  const resolved =
    mode === 'dark'
      ? {
          primary: '#5cdb95',
          background: '#09161b',
          paper: '#11222a',
          text: '#edfff6',
          muted: '#b5ddcf',
          divider: '#2a4854',
        }
      : {
          primary: '#176b49',
          background: '#f5f9f8',
          paper: '#ffffff',
          text: '#11222a',
          muted: '#45616b',
          divider: '#d7e5df',
        };
  const theme = useMemo(
    () =>
      createTheme({
        palette: {
          mode,
          primary: { main: resolved.primary },
          background: {
            default: resolved.background,
            paper: resolved.paper,
          },
          text: {
            primary: resolved.text,
            secondary: resolved.muted,
          },
          divider: resolved.divider,
        },
        shape: { borderRadius: 12 },
        components: {
          MuiPaper: {
            styleOverrides: {
              root: {
                backgroundImage: 'none',
                backgroundColor: 'var(--workspace-surface)',
              },
            },
          },
          MuiButton: {
            defaultProps: { disableElevation: true },
            styleOverrides: {
              root: {
                minHeight: 36,
                borderRadius: 'var(--workspace-radius-control)',
                textTransform: 'none',
                fontWeight: 600,
                paddingInline: 13,
              },
            },
          },
          MuiIconButton: {
            styleOverrides: {
              root: { borderRadius: 'var(--workspace-radius-tool)' },
            },
          },
          MuiOutlinedInput: {
            styleOverrides: {
              root: {
                borderRadius: 'var(--workspace-radius-control)',
                backgroundColor: 'var(--workspace-surface-input)',
              },
            },
          },
        },
        typography: {
          fontFamily: 'var(--font-sans)',
          fontSize: 14,
          h1: {
            fontFamily: 'var(--font-heading)',
            fontSize: 'var(--type-display-size)',
            fontWeight: 650,
            lineHeight: 'var(--type-display-leading)',
            letterSpacing: 'var(--type-tracking-display)',
          },
          h2: {
            fontFamily: 'var(--font-heading)',
            fontSize: 'var(--type-title-size)',
            fontWeight: 650,
            lineHeight: 'var(--type-title-leading)',
          },
          h3: {
            fontFamily: 'var(--font-heading)',
            fontSize: 'var(--type-heading-size)',
            fontWeight: 600,
            lineHeight: 'var(--type-heading-leading)',
          },
          h4: {
            fontFamily: 'var(--font-heading)',
            fontSize: '1.125rem',
            fontWeight: 600,
            lineHeight: 1.35,
          },
          h5: { fontFamily: 'var(--font-heading)' },
          h6: { fontFamily: 'var(--font-heading)' },
          subtitle1: { fontSize: '1rem', fontWeight: 600, lineHeight: 1.4 },
          subtitle2: { fontSize: '0.875rem', fontWeight: 600, lineHeight: 1.4 },
          body1: { fontSize: 'var(--text-base)', lineHeight: 1.5 },
          body2: { fontSize: '0.8125rem', lineHeight: 1.5 },
          button: { fontSize: '0.875rem', fontWeight: 600, lineHeight: 1.25 },
          caption: { fontSize: '0.75rem', lineHeight: 1.4 },
        },
      }),
    [mode, resolved]
  );
  useEffect(() => {
    document.documentElement.dataset.theme = mode;
  }, [mode]);
  return <ThemeProvider theme={theme}>{children}</ThemeProvider>;
}

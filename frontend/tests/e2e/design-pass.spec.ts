import { expect, test } from '@playwright/test';

const scenarioResponse = {
  items: [
    {
      id: 2,
      scenario_id: 'rainy-crossing',
      name: 'Rainy crossing',
      annotation: 'GNSS resilience experiment',
    },
    {
      id: 1,
      scenario_id: 'urban-baseline',
      name: 'Urban baseline',
      annotation: 'Reference route',
    },
  ],
  total: 2,
  offset: 0,
  limit: 100,
};

const runDetailResponse = {
  run_id: 'run-1',
  status: 'finished',
  running: false,
  map: 'Town07',
  tick: 1200,
  max_ticks: 1200,
  partial: false,
  scenario_id: 'rainy-crossing',
  scenario_name: 'Rainy crossing',
  modified_at: 1700000100,
  created_at: 1700000000,
  queue_position: null,
  error: null,
  configuration: {
    map_name: 'Town07',
    max_ticks: 1200,
    current_time: 1200,
    run_id: 'run-1',
  },
  artifacts: [],
  has_results: false,
};

test.describe('CAVISE redesign visual pass', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/auth/me', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify({
          login: 'operator',
          role: 'operator',
          authentication_enabled: true,
        }),
      })
    );
    await page.route('**/api/ws/simulation', (route) => route.abort());
    await page.route('**/api/v1/scenarios?*', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify(scenarioResponse),
      })
    );
    await page.route('**/api/v1/runs', (route) =>
      route.fulfill({ contentType: 'application/json', body: '[]' })
    );
    await page.route('**/api/v1/runs/run-1/details', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify(runDetailResponse),
      })
    );
    await page.route('**/api/health', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', db: 'connected' }),
      })
    );
  });

  for (const theme of ['light', 'dark'] as const) {
    test(`keeps ${theme} surfaces, focus and density coherent`, async ({
      page,
    }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/');

      await expect(
        page.getByRole('heading', { name: 'Dashboard', exact: true })
      ).toBeVisible();
      await expect(page.getByText('Current draft')).toBeVisible();
      await page.screenshot({
        path: `test-results/dashboard-pass-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
        fullPage: false,
      });

      const rootTheme = await page.locator('html').getAttribute('data-theme');
      expect(rootTheme).toBe(theme);
      const tokens = await page.evaluate(() => {
        const root = document.documentElement;
        const content = document.querySelector('.workspace-content');
        return {
          canvas: getComputedStyle(root).getPropertyValue(
            '--workspace-bg-gradient'
          ),
          surface: getComputedStyle(root).getPropertyValue('--surface-card'),
          border: getComputedStyle(root).getPropertyValue('--workspace-border'),
          contentBackground: content
            ? getComputedStyle(content).backgroundImage
            : '',
        };
      });
      expect(tokens.canvas).not.toBe('');
      expect(tokens.surface).not.toBe('');
      expect(tokens.border).not.toBe('');
      expect(tokens.contentBackground).toContain('gradient');
      expect(
        await page
          .locator('.workspace-topbar')
          .evaluate((element) => getComputedStyle(element).backgroundImage)
      ).toContain('gradient');
      await expect(
        page.locator('[data-icon="scenarios"]').first()
      ).toBeVisible();

      await page
        .getByRole('navigation', { name: 'Main navigation' })
        .getByRole('link', { name: 'Scenarios', exact: true })
        .click();
      await page.waitForTimeout(500);
      await expect(
        page.getByRole('heading', { name: 'Scenarios', exact: true })
      ).toBeVisible();
      await page.getByRole('searchbox', { name: 'Search scenarios' }).focus();
      await expect(
        page.getByRole('searchbox', { name: 'Search scenarios' })
      ).toBeFocused();

      await page.screenshot({
        path: `test-results/design-pass-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
        fullPage: false,
      });
    });
  }

  for (const theme of ['light', 'dark'] as const) {
    test(`opens remaining workspace routes in ${theme} mode`, async ({
      page,
    }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });
      const routes = [
        ['/settings', 'Settings'],
        ['/runs', 'Runs'],
        ['/experiments', 'Experiments'],
        ['/replay', 'Replay'],
      ] as const;

      for (const [route, heading] of routes) {
        await page.goto(route);
        await expect(
          page.getByRole('heading', { name: heading, exact: true })
        ).toBeVisible();
        await page.waitForTimeout(350);
        await page.screenshot({
          path: `test-results/route-${heading.toLowerCase()}-${theme}.png`,
          animations: 'disabled',
          caret: 'hide',
          fullPage: false,
        });
      }

      await page.goto('/runs/run-1');
      await expect(
        page.getByRole('heading', { name: 'Rainy crossing', exact: true })
      ).toBeVisible();
      await page.screenshot({
        path: `test-results/route-run-details-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
        fullPage: true,
      });

      await page.goto('/route-that-does-not-exist');
      await expect(page.getByText('404', { exact: true })).toBeVisible();
      await page.waitForTimeout(1_000);
      await page.screenshot({
        path: `test-results/route-not-found-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
        fullPage: true,
      });
    });
  }

  for (const theme of ['light', 'dark'] as const) {
    test(`keeps editor chrome coherent in ${theme} mode`, async ({ page }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/editor');
      await expect(page.locator('.sm-loader-root')).toHaveCount(0, {
        timeout: 30_000,
      });
      await expect(page.getByTestId('editor-canvas')).toBeVisible();
      await expect(page.locator('.editor-navigation')).toBeVisible();
      await expect(page.locator('.stp-root')).toBeVisible();
      await expect(
        page.locator('[data-icon="scenarios"]').first()
      ).toBeVisible();
      await page.waitForTimeout(1_000);
      await page.screenshot({
        path: `test-results/editor-pass-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
        fullPage: true,
      });
    });
  }
});

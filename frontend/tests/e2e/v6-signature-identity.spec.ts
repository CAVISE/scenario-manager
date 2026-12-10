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

test.describe('CAVISE V6 signature identity', () => {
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
    await page.route('**/api/health', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', db: 'connected' }),
      })
    );
  });

  for (const theme of ['light', 'dark'] as const) {
    test(`keeps ${theme} CAVISE signature surfaces distinct`, async ({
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
        page.locator('.workspace-page-heading--workspace')
      ).toBeVisible();
      await expect(page.locator('.dashboard-draft')).toBeVisible();
      const dashboardSurfaces = await page.evaluate(() => {
        const root = document.documentElement;
        const draft = document.querySelector('.dashboard-draft');
        const selector = document.querySelector('.workspace-current');
        const style = (element: Element | null) =>
          element ? getComputedStyle(element) : null;
        return {
          signatureToken: getComputedStyle(root).getPropertyValue(
            '--workspace-gradient-signature'
          ),
          draftBackground: style(draft)?.backgroundImage ?? '',
          selectorBackground: style(selector)?.backgroundImage ?? '',
        };
      });
      expect(dashboardSurfaces.signatureToken).toContain('gradient');
      expect(dashboardSurfaces.draftBackground).toContain('gradient');
      expect(dashboardSurfaces.selectorBackground).toContain('gradient');
      await expect(page.locator('.dashboard-draft__open')).toHaveClass(
        /workspace-button--primary/
      );
      await page.screenshot({
        path: `test-results/v6-dashboard-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/scenarios');
      await expect(page.locator('[data-icon="search"]')).toBeVisible();
      await expect(
        page.getByRole('searchbox', { name: 'Search scenarios' })
      ).toBeVisible();
      await page.screenshot({
        path: `test-results/v6-scenarios-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/runs');
      await expect(page.locator('.workspace-run-summary')).toBeVisible();
      const summaryGeometry = await page.evaluate(() => {
        const summary = document.querySelector('.workspace-run-summary');
        const cells = [
          ...document.querySelectorAll('.workspace-run-summary > div'),
        ];
        return {
          summaryRadius: summary ? getComputedStyle(summary).borderRadius : '',
          cellRadii: cells.map((cell) => getComputedStyle(cell).borderRadius),
          cellBackgrounds: cells.map(
            (cell) => getComputedStyle(cell).backgroundImage
          ),
        };
      });
      expect(summaryGeometry.summaryRadius).not.toBe('0px');
      expect(
        summaryGeometry.cellRadii.every((radius) => radius === '0px')
      ).toBe(true);
      expect(
        summaryGeometry.cellBackgrounds.every(
          (background) => background === 'none'
        )
      ).toBe(true);
      await page.screenshot({
        path: `test-results/v6-runs-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/experiments');
      const experimentsBackground = await page
        .locator('.workspace-research-intro')
        .evaluate((element) => getComputedStyle(element).backgroundImage);
      expect(experimentsBackground).toContain('gradient');
      await page.screenshot({
        path: `test-results/v6-experiments-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/replay');
      const replayBackground = await page
        .locator('.workspace-replay-stage')
        .evaluate((element) => getComputedStyle(element).backgroundImage);
      expect(replayBackground).toContain('gradient');
      expect(replayBackground).not.toBe(experimentsBackground);
      await page.screenshot({
        path: `test-results/v6-replay-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/settings');
      const settingsWidths = await page.evaluate(() => {
        const security = document.querySelector(
          '.workspace-settings-card--security'
        );
        const scenario = document.querySelector(
          '.workspace-settings-card--scenario'
        );
        return {
          security: security?.getBoundingClientRect().width ?? 0,
          scenario: scenario?.getBoundingClientRect().width ?? 0,
        };
      });
      expect(
        Math.abs(settingsWidths.security - settingsWidths.scenario)
      ).toBeLessThan(2);
      await page.screenshot({
        path: `test-results/v6-settings-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });
    });
  }
});

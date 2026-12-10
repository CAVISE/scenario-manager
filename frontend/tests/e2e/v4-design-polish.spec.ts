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

test.describe('CAVISE V4 design system pass', () => {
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
    test(`keeps ${theme} workspace surfaces and action hierarchy coherent`, async ({
      page,
    }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });

      await page.goto('/settings');
      await expect(
        page.getByRole('heading', { name: 'Account security', exact: true })
      ).toBeVisible();
      await expect(page.getByRole('switch', { name: 'Theme' })).toHaveCount(0);
      const settingsLayout = await page
        .locator('.workspace-settings-grid')
        .evaluate((element) => {
          const styles = getComputedStyle(element);
          const columns = [
            ...element.querySelectorAll('.workspace-settings-column'),
          ];
          const cards = [
            ...element.querySelectorAll('.workspace-settings-card'),
          ];
          return {
            columns: styles.gridTemplateColumns,
            columnCount: columns.length,
            cardRadii: cards.map((card) => getComputedStyle(card).borderRadius),
            columnGap: Math.round(
              columns[1].getBoundingClientRect().left -
                columns[0].getBoundingClientRect().right
            ),
          };
        });
      expect(settingsLayout.columnCount).toBe(2);
      expect(settingsLayout.columns.split(' ').length).toBe(2);
      expect(new Set(settingsLayout.cardRadii).size).toBe(1);
      expect(settingsLayout.columnGap).toBeGreaterThanOrEqual(12);

      const buttonRadii = await page
        .locator('.workspace-button')
        .evaluateAll((buttons) =>
          buttons.map((button) => getComputedStyle(button).borderRadius)
        );
      expect(new Set(buttonRadii).size).toBe(1);
      await page.screenshot({
        path: `test-results/v4-settings-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/runs');
      await expect(page.getByText('No simulation runs yet')).toBeVisible();
      await expect(
        page.getByRole('link', { name: 'Open editor', exact: true })
      ).toBeVisible();
      await page.screenshot({
        path: `test-results/v4-runs-empty-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });
    });
  }
});

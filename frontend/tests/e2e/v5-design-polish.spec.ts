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

test.describe('CAVISE V5 pixel polish', () => {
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
    test(`keeps ${theme} surfaces and grouped geometry deliberate`, async ({
      page,
    }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });

      await page.goto('/scenarios');
      await expect(
        page.getByRole('heading', { name: 'Scenarios', exact: true })
      ).toBeVisible();
      const listGeometry = await page
        .locator('.workspace-scenario-list')
        .evaluate((list) => {
          const rows = [...list.querySelectorAll('button')];
          const rowStyles = rows.map((row) => {
            const styles = getComputedStyle(row);
            return {
              borderTop: styles.borderTopWidth,
              borderRight: styles.borderRightWidth,
              borderBottom: styles.borderBottomWidth,
              borderLeft: styles.borderLeftWidth,
              radius: styles.borderRadius,
            };
          });
          const listStyles = getComputedStyle(list);
          return {
            rowStyles,
            listBorder: listStyles.borderTopWidth,
            listRadius: listStyles.borderRadius,
            separator: rows[1]
              ? getComputedStyle(rows[1].parentElement!).borderTopWidth
              : '',
          };
        });
      expect(listGeometry.rowStyles.length).toBe(2);
      expect(
        listGeometry.rowStyles.every((row) =>
          [
            row.borderTop,
            row.borderRight,
            row.borderBottom,
            row.borderLeft,
          ].every((border) => border === '0px')
        )
      ).toBe(true);
      expect(listGeometry.listBorder).toBe('1px');
      expect(listGeometry.separator).toBe('1px');
      expect(listGeometry.listRadius).toBe('16px');

      const shellSurfaces = await page.evaluate(() => {
        const get = (selector: string) => {
          const element = document.querySelector(selector);
          if (!element) return null;
          const styles = getComputedStyle(element);
          return {
            background: styles.backgroundColor,
            backgroundImage: styles.backgroundImage,
          };
        };
        return {
          header: get('.workspace-topbar'),
          sidebar: get('.workspace-sidebar'),
          content: get('.workspace-content'),
          action: get('.workspace-button--primary'),
        };
      });
      expect(shellSurfaces.header?.backgroundImage).toContain('gradient');
      expect(shellSurfaces.sidebar?.backgroundImage).toContain('gradient');
      expect(shellSurfaces.content?.backgroundImage).toContain('gradient');
      expect(shellSurfaces.header?.backgroundImage).not.toBe(
        shellSurfaces.sidebar?.backgroundImage
      );

      await page.goto('/settings');
      await expect(
        page.getByRole('heading', { name: 'Account security', exact: true })
      ).toBeVisible();
      const settingsGeometry = await page.evaluate(() => {
        const cards = [
          ...document.querySelectorAll('.workspace-settings-card'),
        ];
        const password = document.querySelector(
          'input[name="current-password"]'
        );
        const root = getComputedStyle(document.documentElement);
        return {
          cardBackgrounds: cards.map((card) => {
            const styles = getComputedStyle(card);
            return `${styles.backgroundColor}|${styles.backgroundImage}`;
          }),
          inputBackground: password
            ? getComputedStyle(password).backgroundColor
            : '',
          insetBackground: root
            .getPropertyValue('--workspace-surface-inset')
            .trim(),
          inputToken: root.getPropertyValue('--workspace-surface-input').trim(),
        };
      });
      expect(new Set(settingsGeometry.cardBackgrounds).size).toBeGreaterThan(1);
      expect(settingsGeometry.inputBackground).not.toBe('');
      expect(settingsGeometry.inputToken).not.toBe(
        settingsGeometry.insetBackground
      );

      await page.goto('/runs');
      await expect(page.getByText('No simulation runs yet')).toBeVisible();
      const emptyHeight = await page
        .locator('.workspace-empty')
        .evaluate((element) =>
          Math.round(element.getBoundingClientRect().height)
        );
      expect(emptyHeight).toBeLessThanOrEqual(210);
      await page.screenshot({
        path: `test-results/v5-runs-empty-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });
    });
  }
});

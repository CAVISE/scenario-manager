import { expect, test } from '@playwright/test';

const accounts = [
  {
    id: 1,
    login: 'admin',
    role: 'admin',
    is_admin: true,
    is_active: true,
  },
  {
    id: 2,
    login: 'operator',
    role: 'operator',
    is_admin: false,
    is_active: true,
  },
  {
    id: 3,
    login: 'viewer',
    role: 'viewer',
    is_admin: false,
    is_active: false,
  },
];

test.describe('CAVISE V7 final visual polish', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/auth/me', (route) =>
      route.fulfill({
        json: {
          login: 'admin',
          role: 'admin',
          authentication_enabled: true,
        },
      })
    );
    await page.route('**/api/auth/users', (route) =>
      route.fulfill({ json: accounts })
    );
    await page.route('**/api/ws/simulation', (route) => route.abort());
    await page.route('**/api/health', (route) =>
      route.fulfill({ json: { status: 'ok', db: 'connected' } })
    );
    await page.route('**/api/v1/scenarios?*', (route) =>
      route.fulfill({
        json: {
          items: [],
          total: 0,
          offset: 0,
          limit: 100,
        },
      })
    );
    await page.route('**/api/v1/runs', (route) => route.fulfill({ json: [] }));
  });

  for (const theme of ['light', 'dark'] as const) {
    test(`keeps ${theme} semantic controls legible`, async ({ page }) => {
      await page.addInitScript((selectedTheme) => {
        window.localStorage.setItem(
          'scenario-manager-preferences',
          JSON.stringify({ state: { theme: selectedTheme }, version: 1 })
        );
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });

      await page.goto('/users');
      await expect(page.getByRole('heading', { name: 'Users' })).toBeVisible();
      await expect(page.locator('[data-icon="refresh"]')).toBeVisible();
      await expect(page.locator('[data-icon="security"]')).toBeVisible();
      await expect(page.locator('[data-icon="account"]')).toBeVisible();
      await expect(page.locator('[data-icon="visibility"]')).toBeVisible();
      await expect(page.locator('[data-icon="pause"]')).toBeVisible();
      await expect(page.locator('[data-icon="more"]')).toHaveCount(3);

      const usersOverflow = await page
        .locator('.workspace-content')
        .evaluate((element) => element.scrollWidth > element.clientWidth);
      expect(usersOverflow).toBe(false);

      await page.getByRole('button', { name: 'Refresh' }).focus();
      await expect(page.getByRole('button', { name: 'Refresh' })).toBeFocused();
      await page.screenshot({
        path: `test-results/v7-users-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });

      await page.goto('/scenarios');
      await expect(page.locator('[data-icon="search"]')).toBeVisible();
      await expect(page.locator('[data-icon="sort"]')).toBeVisible();
      await page.getByRole('searchbox', { name: 'Search scenarios' }).focus();
      await expect(
        page.getByRole('searchbox', { name: 'Search scenarios' })
      ).toBeFocused();
      await page.screenshot({
        path: `test-results/v7-scenarios-${theme}.png`,
        animations: 'disabled',
        caret: 'hide',
      });
    });
  }

  test('keeps settings columns aligned at a compact desktop viewport', async ({
    page,
  }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem(
        'scenario-manager-preferences',
        JSON.stringify({ state: { theme: 'light' }, version: 1 })
      );
    });
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.goto('/settings');

    const widths = await page.evaluate(() => {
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
    expect(Math.abs(widths.security - widths.scenario)).toBeLessThan(2);
    await expect(
      page.locator('.workspace-settings-card--scenario')
    ).toBeVisible();
  });
});

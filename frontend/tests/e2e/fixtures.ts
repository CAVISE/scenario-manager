import { existsSync } from 'node:fs';
import { expect, test as base } from '@playwright/test';

export const test = base.extend({
  page: async ({ page }, provide) => {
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

    await page.route('**/api/assets/**', (route) => {
      const file = `../assets/${new URL(route.request().url()).pathname.split('/api/assets/')[1]}`;
      return existsSync(file)
        ? route.fulfill({ path: file })
        : route.fulfill({ status: 404 });
    });

    await provide(page);
  },
});

export { expect };

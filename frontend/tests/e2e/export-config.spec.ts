import { expect, test } from './fixtures';

test.describe('configuration export', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/ws/simulation', (route) => route.abort());
    await page.route('**/api/v1/config-generators', (route) =>
      route.fulfill({
        json: [
          {
            key: 'carla',
            title: 'CARLA',
            files: [{ key: 'config', title: 'Scenario config' }],
          },
        ],
      })
    );
  });

  test('saves the draft and downloads the CARLA config the backend built', async ({
    page,
  }) => {
    let saved = false;
    await page.route('**/api/v1/scenarios', (route) => {
      if (route.request().method() !== 'POST') return route.fallback();
      saved = true;
      return route.fulfill({
        status: 201,
        json: {
          status: 'success',
          message: 'Scenario created',
          scenario_id: 'e2e-1',
          revision: 1,
        },
      });
    });
    await page.route(
      /\/api\/v1\/scenarios\/e2e-1\/configs\/carla\/config\?revision=1$/,
      (route) =>
        route.fulfill({
          body: 'world: {}\n',
          contentType: 'application/yaml',
          headers: {
            'Content-Disposition': 'attachment; filename="carla_config.yaml"',
          },
        })
    );

    await page.goto('/');
    await page.getByTestId('open-editor').click();
    await expect(page).toHaveURL(/\/editor$/);
    await expect(page.locator('.sm-loader-root')).toHaveCount(0, {
      timeout: 30_000,
    });

    await page.getByRole('button', { name: 'Export configuration' }).click();
    const download = page.waitForEvent('download');
    await page
      .getByRole('menuitem', { name: 'CARLA: Scenario config' })
      .click();
    const artifact = await download;

    expect(saved).toBe(true);
    expect(artifact.suggestedFilename()).toBe('carla_config.yaml');
  });
});

import { expect, test } from '@playwright/test';

const viewports = [
  { width: 1280, height: 800 },
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
  { width: 2560, height: 1440 },
] as const;

test.describe('CAVISE V3 spatial architecture', () => {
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
        body: JSON.stringify({
          items: [
            {
              id: 1,
              scenario_id: 'mock-1',
              name: 'Mock scenario',
              preview: null,
              annotation: 'e2e generated',
            },
          ],
          total: 1,
          offset: 0,
          limit: 100,
        }),
      })
    );
    await page.route('**/api/v1/scenarios/mock-1', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify({
          id: 1,
          revision: 1,
          scenario_id: 'mock-1',
          name_of_scenario: 'Mock scenario',
          content: {
            format_version: 2,
            settings: {},
            scenario_text: [
              ...Array.from({ length: 12 }, (_, index) => ({
                vehicle: 'car',
                path: [
                  {
                    x: 10 + index * 2,
                    y: 20,
                    z: 0,
                    model: 'car',
                    color: '00ff00',
                    scale: 1,
                    rotation: 0,
                    speed: 60,
                    points: [],
                    lidars: [],
                  },
                ],
              })),
              ...Array.from({ length: 6 }, (_, index) => ({
                vehicle: 'building',
                path: [
                  {
                    id: `mock-building-${index + 1}`,
                    name: '',
                    x: 30 + index * 4,
                    y: 10,
                    z: 0,
                    width: 20,
                    depth: 20,
                    height: 20,
                    material: 'concrete',
                    scale: 0.5,
                    rotation: 0,
                  },
                ],
              })),
              {
                vehicle: 'RSU',
                path: [
                  {
                    x: 15,
                    y: 25,
                    z: 0,
                    name: 'rsu_1',
                    model: 'hydrant',
                    tx_power: 10,
                    frequency: 5.9e9,
                    range: 100,
                    protocol: 'ITS-G5',
                  },
                ],
              },
              ...Array.from({ length: 5 }, (_, index) => ({
                vehicle: 'pedestrian',
                path: [
                  {
                    x: 12 + index,
                    y: 22,
                    z: 0,
                    speed: 1.2,
                    cross_factor: 0.5,
                    is_invincible: false,
                    tx_power: 10,
                    frequency: 5.9e9,
                    protocol: 'DSRC',
                    beacon_interval: 1000,
                  },
                ],
              })),
            ],
          },
        }),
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
    test(`keeps editor layers separated at desktop sizes in ${theme}`, async ({
      page,
    }) => {
      test.setTimeout(120_000);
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

      await page.getByRole('button', { name: 'File menu' }).click();
      await page.getByRole('menuitem', { name: 'Upload' }).click();
      const mockScenario = page
        .locator('.upload-scenarios-modal')
        .getByText('Mock scenario', { exact: true });
      await expect(mockScenario).toBeVisible();
      await mockScenario.dispatchEvent('click');
      await page
        .getByRole('button', { name: 'Load onto scene' })
        .dispatchEvent('click');
      await expect(page.getByTestId('scene-graph-count')).not.toHaveText(
        '0 objects'
      );
      await expect(page.locator('.stp-node-name').first()).toBeVisible();
      await page.getByText('Vehicle 01', { exact: true }).click();
      await expect(page.getByText('Car name', { exact: true })).toBeVisible();
      const actionWidths = await page
        .locator('.rp-quick-action')
        .evaluateAll((elements) =>
          elements.map((element) => ({
            clientWidth: element.clientWidth,
            scrollWidth: element.scrollWidth,
          }))
        );
      expect(actionWidths).toHaveLength(2);
      expect(
        actionWidths.every(
          ({ clientWidth, scrollWidth }) => scrollWidth <= clientWidth
        )
      ).toBe(true);

      for (const viewport of viewports) {
        await page.setViewportSize(viewport);
        await page.waitForTimeout(250);

        const layout = await page.evaluate(() => {
          const read = (selector: string) => {
            const element = document.querySelector<HTMLElement>(selector);
            if (!element) return null;
            const rect = element.getBoundingClientRect();
            const style = getComputedStyle(element);
            return {
              top: rect.top,
              right: rect.right,
              bottom: rect.bottom,
              left: rect.left,
              radius: style.borderRadius,
              background: style.backgroundColor,
            };
          };
          return {
            scene: read('.editor-scene-graph-column'),
            toolbar: read('.editor-transform-tools'),
            inspector: read('.rp-root'),
          };
        });

        expect(layout.scene).not.toBeNull();
        expect(layout.toolbar).not.toBeNull();
        expect(layout.inspector).not.toBeNull();
        expect(layout.scene!.top).toBeGreaterThan(layout.toolbar!.bottom);
        expect(layout.toolbar!.right).toBeLessThanOrEqual(
          layout.inspector!.left
        );
        expect(layout.scene!.left).toBeGreaterThan(72);
        expect(layout.inspector!.right).toBeLessThan(viewport.width);
        expect(layout.scene!.radius).not.toBe('0px');
        expect(layout.inspector!.radius).not.toBe('0px');

        await page.screenshot({
          path: `test-results/v3-spatial-${theme}-${viewport.width}x${viewport.height}.png`,
          animations: 'disabled',
          caret: 'hide',
          fullPage: false,
        });
      }
    });
  }
});

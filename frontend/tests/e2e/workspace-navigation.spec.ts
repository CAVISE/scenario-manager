import { expect, test } from './fixtures';
import { mockScenarioList } from './helpers/scenarioApi';

test.describe('workspace scenario library', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/ws/simulation', (route) => route.abort());
    await mockScenarioList(page, [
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
    ]);
  });

  test('filters the scenario library and opens the selected scenario', async ({
    page,
  }) => {
    await page.goto('/scenarios');

    await expect(
      page.getByRole('heading', { name: 'Scenarios' })
    ).toBeVisible();
    await expect(page.getByText('2 scenarios')).toBeVisible();
    await expect(page.getByText('Rainy crossing')).toBeVisible();

    await page
      .getByRole('searchbox', { name: 'Search scenarios' })
      .fill('urban');
    await expect(page.getByText('1 scenarios matching “urban”')).toBeVisible();
    await expect(page.getByText('Rainy crossing')).not.toBeVisible();

    await page.getByText('Urban baseline').click();
    await expect(page).toHaveURL(/\/editor\?scenario=urban-baseline/);
  });

  test('collapses navigation without losing access to workspace pages', async ({
    page,
  }) => {
    await page.goto('/scenarios');
    await page.getByRole('button', { name: 'Collapse navigation' }).click();
    await expect(
      page.getByRole('button', { name: 'Expand navigation' })
    ).toHaveAttribute('aria-expanded', 'false');
    await expect(
      page
        .getByRole('navigation', { name: 'Main navigation' })
        .getByRole('link', { name: 'Settings' })
    ).toBeVisible();
    await page.screenshot({
      path: 'test-results/workspace-collapsed.png',
      fullPage: true,
    });
    await page.getByRole('button', { name: 'Expand navigation' }).click();
    await expect(
      page.getByRole('button', { name: 'Collapse navigation' })
    ).toHaveAttribute('aria-expanded', 'true');
    await page.screenshot({
      path: 'test-results/workspace-library.png',
      fullPage: true,
    });
  });

  test('restores filters from the URL and clears an empty search', async ({
    page,
  }) => {
    await page.goto('/scenarios?q=missing&sort=name');
    await expect(
      page.getByRole('searchbox', { name: 'Search scenarios' })
    ).toHaveValue('missing');
    await expect(page.getByText('No matching scenarios')).toBeVisible();
    await page.reload();
    await expect(
      page.getByRole('searchbox', { name: 'Search scenarios' })
    ).toHaveValue('missing');
    await page.getByRole('button', { name: 'Clear search' }).click();
    await expect(page.getByText('Rainy crossing')).toBeVisible();
    await expect(page).toHaveURL(/sort=name/);
    await expect(
      page.getByRole('searchbox', { name: 'Search scenarios' })
    ).toHaveValue('');
  });

  test('skips navigation with the keyboard', async ({ page }) => {
    await page.goto('/scenarios');
    await expect(
      page.getByRole('heading', { name: 'Scenarios', exact: true })
    ).toBeVisible();
    await page.keyboard.press('Tab');
    await expect(
      page.getByRole('link', { name: 'Skip to content' })
    ).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(
      page.getByRole('region', { name: 'Workspace content' })
    ).toBeFocused();
  });
});

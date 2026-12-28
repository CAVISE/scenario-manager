import { expect, test } from './fixtures';

test('restores a historical version and preserves the draft on conflict', async ({
  page,
}) => {
  const versions = [2, 1];
  let defaultVersion = 2;
  let allowDefaultChange = false;
  const content = { format_version: 2, scenario_text: [], settings: {} };
  const saves: Record<string, unknown>[] = [];
  const summary = (number: number) => ({
    id: number + 100,
    number,
    author_id: 7,
    created_at: '2026-12-01T10:00:00Z',
    previous_version_id: number === 1 ? null : number - 1,
    map: 'Town01',
  });
  await page.route('**/api/v1/scenarios/history-test**', async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;
    if (request.method() === 'PUT' && pathname.endsWith('/default')) {
      if (!allowDefaultChange) {
        return route.fulfill({
          status: 403,
          json: { detail: 'Only the owner can set the default version' },
        });
      }
      defaultVersion = Number(pathname.split('/').at(-2));
      return route.fulfill({ status: 204 });
    }
    if (request.method() === 'PATCH') {
      const body = request.postDataJSON();
      saves.push(body);
      if (!body.save_as_branch && body.expected_revision !== versions[0]) {
        return route.fulfill({
          status: 409,
          json: {
            detail:
              'Scenario was changed in another session; reload before saving',
          },
        });
      }
      const revision = versions[0] + 1;
      versions.unshift(revision);
      return route.fulfill({
        json: {
          status: 'success',
          scenario_id: 'history-test',
          revision,
          version_id: revision,
        },
      });
    }
    if (pathname.endsWith('/versions')) {
      return route.fulfill({
        json: {
          items: versions.map(summary),
          offset: 0,
          limit: 50,
          total: versions.length,
          latest_revision: versions[0],
          default_version_id: defaultVersion + 100,
        },
      });
    }
    if (pathname.includes('/versions/')) {
      const number = Number(pathname.split('/').at(-1));
      return route.fulfill({
        json: {
          ...summary(number),
          latest_revision: versions[0],
          default_version_id: defaultVersion + 100,
          editor_content: content,
          file_: null,
          preview: null,
        },
      });
    }
    return route.fulfill({
      json: {
        id: 1,
        revision: defaultVersion,
        default_version_id: defaultVersion + 100,
        scenario_id: 'history-test',
        name_of_scenario: 'History test',
        content,
        file_: 'Town01.xodr',
        map: 'Town01',
      },
    });
  });

  await page.goto('/editor?scenario=history-test');
  await page.getByRole('button', { name: 'Context', exact: true }).click();
  const name = page.getByRole('textbox', { name: 'Name', exact: true });
  const history = page.getByRole('button', {
    name: 'Version history',
    exact: true,
  });
  const dialog = page.getByRole('dialog', { name: 'Version history' });
  await expect(name).toHaveValue('History test');
  await history.click();
  await expect(
    dialog.getByText('Author #7', { exact: false }).first()
  ).toBeVisible();
  await expect(dialog.locator('time').first()).toHaveAttribute(
    'datetime',
    '2026-12-01T10:00:00Z'
  );
  await dialog.getByRole('button', { name: 'Open version 1' }).click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByText('You are viewing an older version. Latest: version 2.')
  ).toBeVisible();
  await page.getByRole('button', { name: 'Save as new version' }).click();
  await expect(page.getByText('Version 3', { exact: true })).toBeVisible();
  expect(saves[0]).toMatchObject({
    expected_revision: 2,
    source_version_number: 1,
  });
  expect(saves[0]).not.toHaveProperty('scenario');

  // Simulate another editor saving after revision 3 was opened.
  versions.unshift(4);
  await name.fill('Keep this draft');
  await page
    .getByRole('button', { name: 'Save scenario', exact: true })
    .click();
  await expect(
    page.getByText(/Your changes are still in the editor/).first()
  ).toBeVisible();
  await expect(name).toHaveValue('Keep this draft');
  expect(saves[1]).toMatchObject({
    expected_revision: 3,
    source_version_number: 3,
  });

  await history.click();
  await expect(
    dialog.getByRole('button', { name: 'Open version 2' })
  ).toBeVisible();
  const latest = dialog.getByRole('button', { name: 'Load latest version' });
  page.once('dialog', (confirmation) => confirmation.dismiss());
  await latest.click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(name).toHaveValue('Keep this draft');

  await history.click();
  page.once('dialog', (confirmation) => confirmation.accept());
  await latest.click();
  await expect(dialog).toBeHidden();
  await expect(name).toHaveValue('History test');
  await expect(page.getByText('Version 4', { exact: true })).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Save my draft as a new version' })
  ).toBeHidden();

  versions.unshift(5);
  await name.fill('Keep this local name');
  await page
    .getByRole('button', { name: 'Save scenario', exact: true })
    .click();
  const recover = page.getByRole('button', {
    name: 'Save my draft as a new version',
  });
  await expect(recover).toBeVisible();
  await recover.click();
  await expect(page.getByText('Version 6', { exact: true })).toBeVisible();
  expect(saves.at(-1)).toMatchObject({
    save_as_branch: true,
    source_version_number: 4,
    scenario: expect.any(Object),
  });
  expect(saves.at(-1)).not.toHaveProperty('expected_revision');
  expect(saves.at(-1)).not.toHaveProperty('scenario_name');
  expect(saves.at(-1)).not.toHaveProperty('annotation');
  await expect(name).toHaveValue('Keep this local name');
  await expect(
    page.getByRole('button', { name: 'Save changes', exact: true })
  ).toBeVisible();
  await expect(recover).toBeHidden();
  await history.click();
  await expect(
    dialog.getByRole('button', { name: 'Open version 5' })
  ).toBeVisible();
  const setDefault = dialog.getByRole('button', {
    name: 'Set version 5 as default',
  });
  await setDefault.click();
  await expect(dialog.getByRole('alert')).toHaveText(
    'Only the owner can set the default version'
  );
  await expect(
    dialog.getByText('Version 2 · Default', { exact: true })
  ).toBeVisible();

  allowDefaultChange = true;
  await setDefault.click();
  await expect(
    dialog.getByText('Version 5 · Default', { exact: true })
  ).toBeVisible();
  await expect(
    dialog.getByText('Version 6 · Open · Latest', { exact: true })
  ).toBeVisible();
  await expect(
    dialog.getByText('Version 2 · Default', { exact: true })
  ).toBeHidden();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(name).toHaveValue('Keep this local name');
  await expect(
    page.getByRole('button', { name: 'Save changes', exact: true })
  ).toBeVisible();
});

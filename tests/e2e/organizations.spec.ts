import { expect, test, type Locator, type Page } from '@playwright/test';

import { ADMIN_EMAIL, uiLogin } from './auth';

const RUN = Date.now().toString(36);
const DEPARTMENT = `Field Ops-${RUN}`;
const POSITION_TITLE = `Ops Lead-${RUN}`;
const FIRST_NAME = 'Jordan';
const LAST_NAME = `Reed-${RUN}`;
const EMAIL = `e2e.jordan.${RUN}@workpulse.test`;

const SEED_DEPARTMENT = 'People Ops';
const SEED_LOCATION = 'Ho Chi Minh Office';

const HIRE_DATE = '2026-08-01';
const TRANSFER_DATE = '2026-09-01';

async function selectOption(page: Page, scope: Locator, label: string, option: string) {
  await scope.getByLabel(label).click();
  await page.getByRole('option', { name: option, exact: true }).click();
}

function namedRow(page: Page, name: string): Locator {
  return page.getByRole('row').filter({ hasText: name });
}

test.describe.serial('organizations', () => {
  test.beforeEach(async ({ page }) => {
    await uiLogin(page, ADMIN_EMAIL);
  });

  test('create a department and a position; both list as Active', async ({ page }) => {
    await page.goto('/settings/organization/departments');
    await expect(page.getByRole('heading', { name: 'Organization' })).toBeVisible();

    await page.getByRole('button', { name: 'New department' }).click();
    const deptDialog = page.getByRole('dialog');
    await expect(deptDialog.getByRole('heading', { name: 'New department' })).toBeVisible();
    await deptDialog.getByLabel('Name').fill(DEPARTMENT);
    await deptDialog.getByRole('button', { name: 'Create department' }).click();
    await expect(deptDialog).toBeHidden();

    const deptRow = namedRow(page, DEPARTMENT);
    await expect(deptRow).toContainText('Active');

    await page.getByRole('link', { name: 'Positions' }).click();
    await page.getByRole('button', { name: 'New position' }).click();
    const positionDialog = page.getByRole('dialog');
    await expect(positionDialog.getByRole('heading', { name: 'New position' })).toBeVisible();
    await positionDialog.getByLabel('Title').fill(POSITION_TITLE);
    await positionDialog.getByRole('button', { name: 'Create position' }).click();
    await expect(positionDialog).toBeHidden();

    await expect(namedRow(page, POSITION_TITLE)).toContainText('Active');
  });

  test('assigning both to an employee blocks the archive with the visible 409 (Risk 1)', async ({
    page,
  }) => {
    await page.goto('/employees');
    await page.getByRole('button', { name: 'New employee' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.getByRole('heading', { name: 'New employee' })).toBeVisible();
    await dialog.getByLabel('First name').fill(FIRST_NAME);
    await dialog.getByLabel('Last name').fill(LAST_NAME);
    await dialog.getByLabel('Email').fill(EMAIL);
    await selectOption(page, dialog, 'Department', DEPARTMENT);
    await selectOption(page, dialog, 'Position', POSITION_TITLE);
    await selectOption(page, dialog, 'Location', SEED_LOCATION);
    await dialog.getByLabel('Hire date').fill(HIRE_DATE);
    await dialog.getByRole('button', { name: 'Create employee' }).click();
    await expect(dialog).toBeHidden();

    await page.getByLabel('Search employees').fill(EMAIL);
    await expect(page.getByRole('row').filter({ hasText: EMAIL })).toContainText('Active');

    await page.goto('/settings/organization/departments');
    await page.getByRole('button', { name: `Archive ${DEPARTMENT}`, exact: true }).click();
    await expect(
      page.getByText(
        'This department still has active employees. Transfer or terminate them before archiving.',
      ),
    ).toBeVisible();
    await expect(namedRow(page, DEPARTMENT)).toContainText('Active');
  });

  test('once the employee transfers out, archive and restore round-trip', async ({ page }) => {
    await page.goto('/employees');
    await page.getByLabel('Search employees').fill(EMAIL);
    await expect(page.getByText('Showing 1 employee')).toBeVisible();
    await page
      .getByRole('row')
      .filter({ hasText: EMAIL })
      .getByRole('link', { name: `${FIRST_NAME} ${LAST_NAME}` })
      .click();
    await expect(page).toHaveURL(/\/employees\/[0-9a-f-]{36}$/, { timeout: 30_000 });

    await page.getByRole('button', { name: 'Transfer employee' }).click();
    const transferDialog = page.getByRole('dialog');
    await expect(
      transferDialog.getByRole('heading', { name: 'Transfer employee' }),
    ).toBeVisible();
    await selectOption(page, transferDialog, 'Department', SEED_DEPARTMENT);
    await transferDialog.getByLabel('Effective from').fill(TRANSFER_DATE);
    await transferDialog.getByRole('button', { name: 'Record transfer' }).click();
    await expect(transferDialog).toBeHidden();

    await page.goto('/settings/organization/departments');
    await page.getByRole('button', { name: `Archive ${DEPARTMENT}`, exact: true }).click();
    await expect(page.getByText('Department archived')).toBeVisible();
    await expect(namedRow(page, DEPARTMENT)).toBeHidden();

    await page.getByRole('button', { name: 'Include archived' }).click();
    await expect(namedRow(page, DEPARTMENT)).toContainText('Archived');

    await page.getByRole('button', { name: `Restore ${DEPARTMENT}`, exact: true }).click();
    await expect(page.getByText('Department restored')).toBeVisible();
    await expect(namedRow(page, DEPARTMENT)).toContainText('Active');
  });
});

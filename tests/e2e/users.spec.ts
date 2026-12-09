import { expect, test, type Locator, type Page } from '@playwright/test';

import { ADMIN_EMAIL, HR_EMAIL, uiLogin } from './auth';

const RUN = Date.now().toString(36);
const NEW_EMAIL = `e2e.user.${RUN}@workpulse.test`;
const NEW_PASSWORD = 'e2e-password-123';
const UPDATED_PASSWORD = 'e2e-password-456';

async function selectOption(page: Page, scope: Locator, label: string, option: string) {
  await scope.getByLabel(label).click();
  await page.getByRole('option', { name: option, exact: true }).click();
}

test.describe.serial('users', () => {
  test('admin creates and deactivates a user through the UI', async ({ page }) => {
    await uiLogin(page, ADMIN_EMAIL);
    await page.goto('/settings/users');
    await expect(page.getByRole('heading', { name: 'Users' })).toBeVisible();
    await expect(page.getByRole('row').filter({ hasText: ADMIN_EMAIL })).toBeVisible();

    await page.getByRole('button', { name: 'New user' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.getByRole('heading', { name: 'New user' })).toBeVisible();
    await dialog.getByLabel('Email').fill(NEW_EMAIL);
    await dialog.getByLabel('Password').fill(NEW_PASSWORD);
    await selectOption(page, dialog, 'Role', 'Employee');
    await dialog.getByRole('button', { name: 'Create user' }).click();
    await expect(dialog).toBeHidden();

    await page.getByRole('textbox', { name: 'Search users' }).fill(NEW_EMAIL);
    const row = page.getByRole('row').filter({ hasText: NEW_EMAIL });
    await expect(row).toContainText('Active');

    await page.getByRole('button', { name: /Account menu/ }).click();
    await page.getByRole('menuitem', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await uiLogin(page, `  ${NEW_EMAIL.toUpperCase()}  `, NEW_PASSWORD);
    await page.getByRole('button', { name: /Account menu/ }).click();
    await page.getByRole('menuitem', { name: 'Change password' }).click();
    const changeDialog = page.getByRole('dialog');
    await changeDialog.getByLabel('Current password').fill(NEW_PASSWORD);
    await changeDialog.getByLabel('New password', { exact: true }).fill(UPDATED_PASSWORD);
    await changeDialog.getByLabel('Confirm new password').fill(UPDATED_PASSWORD);
    await changeDialog.getByRole('button', { name: 'Change password' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await uiLogin(page, NEW_EMAIL, UPDATED_PASSWORD);
    await page.getByRole('button', { name: /Account menu/ }).click();
    await page.getByRole('menuitem', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await uiLogin(page, ADMIN_EMAIL);
    await page.goto('/settings/users');
    await page.getByRole('textbox', { name: 'Search users' }).fill(NEW_EMAIL);
    const createdRow = page.getByRole('row').filter({ hasText: NEW_EMAIL });
    await expect(createdRow).toContainText('Active');

    await createdRow.getByRole('button', { name: `Deactivate ${NEW_EMAIL}` }).click();
    const confirm = page.getByRole('dialog');
    await confirm.getByRole('button', { name: 'Deactivate' }).click();
    await expect(confirm).toBeHidden();
    await expect(createdRow).toContainText('Inactive');
  });

  test('a non-admin cannot see or reach the users page', async ({ page }) => {
    await uiLogin(page, HR_EMAIL);

    await expect(page.getByRole('link', { name: 'Users' })).toHaveCount(0);

    await page.goto('/settings/users');
    await expect(page).toHaveURL(/\/dashboard$/);
  });
});

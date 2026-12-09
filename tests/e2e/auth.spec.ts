import { expect, test } from '@playwright/test';

import { API_URL, ADMIN_EMAIL, uiLogin } from './auth';

const DEV_TENANT = '00000000-0000-4000-8000-000000000001';
const DEV_ADMIN = '00000000-0000-4000-8000-000000000011';

test.describe.serial('auth', () => {
  test('unauthenticated visits to protected routes redirect to login', async ({ page }) => {
    for (const path of ['/dashboard', '/overtime', '/profile']) {
      await page.goto(path);
      await expect(page).toHaveURL(/\/login$/);
    }
  });

  test('bad credentials keep the user on the login page with the error state', async ({
    page,
  }) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill(ADMIN_EMAIL);
    await page.getByLabel('Password', { exact: true }).fill('not-the-password');
    await page.getByRole('button', { name: 'Sign in' }).click();

    const alert = page.getByRole('alert').filter({ hasText: 'Email or password is incorrect.' });
    await expect(alert).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
  });

  test('a seeded user signs in through the UI and lands on the dashboard', async ({ page }) => {
    await uiLogin(page, ADMIN_EMAIL);

    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
    const account = page.getByRole('button', { name: /Account menu/ });
    await expect(account).toBeVisible();
    await account.click();
    await expect(page.getByText(ADMIN_EMAIL)).toBeVisible();
  });

  test('signing out ends the session', async ({ page }) => {
    await uiLogin(page, ADMIN_EMAIL);
    await page.getByRole('button', { name: /Account menu/ }).click();
    await page.getByRole('menuitem', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/login$/);
  });

  test('a stale session cookie self-heals to the login page instead of looping', async ({
    context,
    page,
  }) => {
    await context.addCookies([
      { name: 'wp_session', value: 'stale-but-present', domain: 'localhost', path: '/' },
    ]);
    await page.goto('/dashboard');

    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByLabel('Email')).toBeVisible();
  });

  test('a request carrying only the legacy dev-identity headers is rejected', async ({
    request,
  }) => {
    const response = await request.get(`${API_URL}/api/v1/employees`, {
      headers: {
        'X-Tenant-Id': DEV_TENANT,
        'X-Actor-Id': DEV_ADMIN,
        'X-Role': 'admin',
      },
    });

    expect(response.status()).toBe(401);
    expect((await response.json()).error?.code).toBe('unauthenticated');
  });
});

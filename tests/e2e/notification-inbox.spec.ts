import { expect, test } from '@playwright/test';

import { WORKER_EMAIL, uiLogin } from './auth';

const FIRST_SUBJECT = 'E2E fixture: leave approved';

test.describe.serial('notification inbox', () => {
  test('badge → dropdown → mark one → mark all read', async ({ page }) => {
    await uiLogin(page, WORKER_EMAIL);

    const badge = page.getByTestId('notification-unread-badge');
    const bell = page.getByTestId('notification-bell');
    await expect(badge).toHaveText('3');
    await expect(bell).toHaveAccessibleName('Notifications, 3 unread');

    await bell.click();
    await expect(page.getByTestId('notification-preview')).toHaveCount(3);
    await expect(
      page
        .getByTestId('notification-preview')
        .filter({ hasText: FIRST_SUBJECT }),
    ).toBeVisible();
    await page
      .getByRole('menuitem', { name: 'View all notifications' })
      .click();
    await expect(page).toHaveURL(/\/notifications$/);
    await expect(page.getByRole('menu')).toHaveCount(0);

    const rows = page.getByTestId('notification-row');
    await expect(rows).toHaveCount(3);
    await expect(page.getByRole('main').getByText('3 unread')).toBeVisible();
    await expect(rows.filter({ hasText: 'Unread' })).toHaveCount(3);
    await expect(
      rows.filter({ hasText: 'E2E fixture: leave request' }),
    ).toContainText('A leave request is waiting for a decision.');

    const firstRow = rows.filter({ hasText: FIRST_SUBJECT });
    await firstRow.getByRole('button', { name: /^Mark read:/ }).click();
    await expect(badge).toHaveText('2');
    await expect(firstRow).toHaveAttribute('data-read-state', 'read');
    await expect(firstRow.getByText('Read', { exact: true })).toBeVisible();

    await page.getByRole('button', { name: 'Mark all read' }).click();

    await expect(badge).toHaveCount(0);
    await expect(page.getByText('You’re all caught up')).toBeVisible();
    await expect(rows.filter({ hasText: 'Unread' })).toHaveCount(0);
    for (const row of await rows.all()) {
      await expect(row).toHaveAttribute('data-read-state', 'read');
    }

    expect(new URL(page.url()).pathname).toBe('/notifications');
  });
});

import { expect, test, type Page } from '@playwright/test';

import { WORKER_EMAIL, closeOpenRecords, uiLogin } from './auth';

function workdayISO(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}

async function openAttendance(page: Page, workday: string): Promise<void> {
  await page.goto('/attendance');
  await expect(page.getByRole('heading', { name: 'Attendance', exact: true })).toBeVisible();
  await page.getByLabel('Date', { exact: true }).fill(workday);
  await expect(page.getByTestId('check-in-panel')).toBeVisible();
}

test.describe.serial('attendance', () => {
  test('check in → record opens → check out; a duplicate check-in shows the 409', async ({
    context,
    page,
  }) => {
    await uiLogin(page, WORKER_EMAIL);
    await closeOpenRecords(context);

    const workday = workdayISO();
    await openAttendance(page, workday);

    const openRecord = page.getByTestId('open-record');
    await expect(page.getByRole('button', { name: 'Check in' })).toBeVisible();

    const staleTab = await context.newPage();
    await openAttendance(staleTab, workday);
    await expect(staleTab.getByRole('button', { name: 'Check in' })).toBeVisible();

    await page.getByRole('button', { name: 'Check in' }).click();
    await expect(openRecord).toBeVisible();

    const recordRow = page
      .getByTestId('attendance-records')
      .getByRole('row')
      .filter({ hasText: 'Wendy Worker' });
    await expect(recordRow.first()).toContainText('Open');

    await staleTab.getByRole('button', { name: 'Check in' }).click();
    await expect(staleTab.getByTestId('check-in-panel').getByRole('alert')).toContainText(
      'already checked in',
    );

    await page.getByRole('button', { name: 'Check out' }).click();
    await expect(openRecord).toBeHidden();
    await expect(recordRow.first()).not.toContainText('Open');

    await staleTab.close();
  });
});

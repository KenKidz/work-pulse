import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

import {
  API_URL,
  MANAGER_EMAIL,
  WORKER_EMAIL,
  boardWorkdayMismatch,
  closeOpenRecords,
  uiLogin,
} from './auth';

const CHECK_IN_URL = `${API_URL}/api/v1/attendance/check-ins`;
const BOARD_WS_URL = `${API_URL.replace(/^http/, 'ws')}/api/v1/realtime/board`;
const WORKER_NAME = 'Wendy Worker';

async function loggedIn(
  browser: Browser,
  email: string,
): Promise<{ context: BrowserContext; page: Page }> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await uiLogin(page, email);
  return { context, page };
}

function liveBanner(page: Page) {
  return page.getByText('Live', { exact: true });
}

function workerRow(page: Page, status: string) {
  return page.getByTestId(`presence-${status}`).filter({ hasText: WORKER_NAME });
}

test.describe.serial('command center', () => {
  test('a check-in reaches the wall in under 2s without a reload', async ({ browser }) => {
    const worker = await loggedIn(browser, WORKER_EMAIL);
    await closeOpenRecords(worker.context);

    const manager = await loggedIn(browser, MANAGER_EMAIL);
    const workdayMismatch = await boardWorkdayMismatch(manager.context);
    test.skip(workdayMismatch !== null, workdayMismatch ?? undefined);
    await manager.page.goto('/command-center');
    await expect(manager.page.getByTestId('presence-table')).toBeVisible();
    await expect(liveBanner(manager.page)).toBeVisible();

    await worker.page.goto('/attendance');
    await expect(worker.page.getByRole('button', { name: 'Check in' })).toBeVisible();
    const [checkIn] = await Promise.all([
      worker.page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url() === CHECK_IN_URL,
      ),
      worker.page.getByRole('button', { name: 'Check in' }).click(),
    ]);
    expect(checkIn.status(), await checkIn.text()).toBe(201);
    const record = (await checkIn.json()) as { late: boolean };

    const started = Date.now();
    await expect(workerRow(manager.page, 'present')).toBeVisible({ timeout: 2_000 });
    const elapsed = Date.now() - started;
    expect(elapsed, `live delta took ${elapsed}ms (> 2s)`).toBeLessThan(2_000);

    if (record.late) {
      await expect(workerRow(manager.page, 'present').getByText(/^Late/)).toBeVisible();
    } else {
      await expect(workerRow(manager.page, 'present').getByText(/^Late/)).toHaveCount(0);
    }

    await worker.page.getByRole('button', { name: 'Check out' }).click();
    await expect(workerRow(manager.page, 'checked_out')).toBeVisible({ timeout: 2_000 });

    await worker.context.close();
    await manager.context.close();
  });

  test('a dropped socket reconnects and resyncs from a fresh snapshot', async ({ browser }) => {
    const worker = await loggedIn(browser, WORKER_EMAIL);
    await closeOpenRecords(worker.context);

    const managerContext = await browser.newContext();
    await managerContext.addInitScript(() => {
      const OriginalWebSocket = window.WebSocket;
      const sockets: WebSocket[] = [];
      class TrackingWebSocket extends OriginalWebSocket {
        constructor(url: string | URL, protocols?: string | string[]) {
          super(url, protocols);
          sockets.push(this);
        }
      }
      window.WebSocket = TrackingWebSocket as unknown as typeof WebSocket;
      (window as unknown as { __wpE2ESockets?: WebSocket[] }).__wpE2ESockets = sockets;
    });
    const managerPage = await managerContext.newPage();
    await uiLogin(managerPage, MANAGER_EMAIL);
    const workdayMismatch = await boardWorkdayMismatch(managerContext);
    test.skip(workdayMismatch !== null, workdayMismatch ?? undefined);
    await managerPage.goto('/command-center');
    await expect(managerPage.getByTestId('presence-table')).toBeVisible();
    await expect(liveBanner(managerPage)).toBeVisible();

    await managerContext.setOffline(true);
    await managerPage.evaluate(() => {
      const sockets = (window as unknown as { __wpE2ESockets?: WebSocket[] }).__wpE2ESockets;
      for (const socket of sockets ?? []) {
        socket.close();
      }
    });
    await expect(managerPage.getByText('Live updates unavailable')).toBeVisible();
    await expect(managerPage.getByTestId('presence-table')).toBeVisible();

    await worker.page.goto('/attendance');
    await expect(worker.page.getByRole('button', { name: 'Check in' })).toBeVisible();
    await worker.page.getByRole('button', { name: 'Check in' }).click();
    await expect(worker.page.getByTestId('open-record')).toBeVisible();
    await expect(workerRow(managerPage, 'present')).toHaveCount(0);

    await managerContext.setOffline(false);
    await expect(workerRow(managerPage, 'present')).toBeVisible({ timeout: 20_000 });
    await expect(liveBanner(managerPage)).toBeVisible();

    await closeOpenRecords(worker.context);
    await worker.context.close();
    await managerContext.close();
  });

  test('an employee neither sees nor reaches the command center', async ({ browser }) => {
    const worker = await loggedIn(browser, WORKER_EMAIL);

    await expect(worker.page.getByRole('link', { name: 'Command center' })).toHaveCount(0);

    await worker.page.goto('/command-center');
    await expect(worker.page).toHaveURL(/\/dashboard$/);
    await expect(worker.page.getByTestId('presence-table')).toHaveCount(0);

    await worker.context.close();
  });

  test('a cookie-less WebSocket upgrade is rejected with zero frames', async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('/login');

    const outcome = await page.evaluate(
      (url) =>
        new Promise<{ opened: boolean; frames: number; closed: boolean }>((resolve) => {
          const socket = new WebSocket(url);
          let opened = false;
          let frames = 0;
          let closed = false;
          const finish = () => resolve({ opened, frames, closed });
          socket.onopen = () => {
            opened = true;
          };
          socket.onmessage = () => {
            frames += 1;
          };
          socket.onclose = () => {
            closed = true;
            setTimeout(finish, 250);
          };
          setTimeout(finish, 5_000);
        }),
      BOARD_WS_URL,
    );

    expect(outcome.opened).toBe(false);
    expect(outcome.closed).toBe(true);
    expect(outcome.frames).toBe(0);

    await context.close();
  });
});

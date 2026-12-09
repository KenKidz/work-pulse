import {
  expect,
  request as playwrightRequest,
  type APIRequestContext,
  type BrowserContext,
  type Page,
} from '@playwright/test';

export const API_URL = "http://localhost:8000";

export const SEEDED_PASSWORD = "workpulse-dev";

export const ADMIN_EMAIL = "admin@workpulse.test";
export const HR_EMAIL = "hr@workpulse.test";
export const FINANCE_EMAIL = "finance@workpulse.test";
export const WORKER_EMAIL = "worker@workpulse.test";
export const WORKER_EMPLOYEE_ID = "00000000-0000-4000-8000-000000000021";
export const MANAGER_EMAIL = "manager@workpulse.test";
export const MANAGER_EMPLOYEE_ID = "00000000-0000-4000-8000-000000000023";
export const PEER_EMAIL = "peer@workpulse.test";

export async function uiLogin(
  page: Page,
  email: string,
  password: string = SEEDED_PASSWORD,
): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/dashboard$/);
}

export async function apiLogin(email: string): Promise<APIRequestContext> {
  const context = await playwrightRequest.newContext({ baseURL: API_URL });
  const response = await context.post("/api/v1/auth/login", {
    data: { email, password: SEEDED_PASSWORD },
  });
  expect(response.status(), await response.text()).toBe(200);
  return context;
}

export async function closeOpenRecords(context: BrowserContext): Promise<void> {
  const response = await context.request.get(
    `${API_URL}/api/v1/attendance/records?page_size=100`,
  );
  expect(response.status(), await response.text()).toBe(200);
  const { items } = (await response.json()) as {
    items: { id: string; checked_out_at: string | null }[];
  };
  for (const record of items.filter((item) => item.checked_out_at === null)) {
    const closed = await context.request.post(
      `${API_URL}/api/v1/attendance/records/${record.id}/check-out`,
      { data: {} },
    );
    expect(closed.status(), await closed.text()).toBe(200);
  }
}

export async function boardWorkdayMismatch(
  context: BrowserContext,
): Promise<string | null> {
  const response = await context.request.get(`${API_URL}/api/v1/realtime/board`);
  expect(response.status(), await response.text()).toBe(200);
  const { date } = (await response.json()) as { date: string };
  const workday = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Ho_Chi_Minh",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  if (date === workday) return null;
  return `wall is on ${date} but the worker's HCM workday is ${workday} — the live check-in cannot appear on the server-UTC board`;
}

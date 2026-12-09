import { defineConfig, devices } from '@playwright/test';

const clickhouseUrl = process.env.CLICKHOUSE_URL;

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: 'list',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
  },

  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],

  webServer: [
    {
      command: 'uv run uvicorn app.main:app --port 8000',
      cwd: 'apps/api',
      url: 'http://localhost:8000/healthz',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: clickhouseUrl
        ? { ...process.env, CLICKHOUSE_URL: clickhouseUrl }
        : undefined,
    },
    {
      command: 'pnpm run dev',
      cwd: 'apps/web',
      url: 'http://localhost:3000/employees',
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
    },
  ],
});

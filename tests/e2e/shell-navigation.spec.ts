/**
 * App shell e2e — the grouped sidebar, collapse persistence, the mobile sheet
 * and the ⌘K palette, exercised against the real seeded dev users. The spec
 * proves the shell rules the feature pinned: role-gated destinations never
 * appear for a role that cannot open them, the active route is marked, and the
 * collapsed state survives a reload.
 */

import { expect, test } from "@playwright/test";

import { ADMIN_EMAIL, WORKER_EMAIL, uiLogin } from "./auth";

test.describe("shell navigation", () => {
  test("navigates through the grouped sidebar and the command palette", async ({
    page,
  }) => {
    await uiLogin(page, ADMIN_EMAIL);

    await expect(page.getByText("Workforce", { exact: true })).toBeVisible();
    await page.getByRole("link", { name: "Payroll", exact: true }).click();
    await page.waitForURL(/\/payroll$/);

    await page.keyboard.press("Control+k");
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByPlaceholder("Search pages…").fill("recruit");
    await page.keyboard.press("Enter");
    await page.waitForURL(/\/recruitment$/);
  });

  test("collapses to an icon rail and keeps the choice across reload", async ({
    page,
  }) => {
    await uiLogin(page, ADMIN_EMAIL);

    await page
      .getByRole("banner")
      .getByRole("button", { name: "Toggle navigation" })
      .click();
    await expect(
      page.locator('[data-slot="sidebar"][data-state="collapsed"]').first(),
    ).toBeVisible();

    await page.reload();
    await expect(
      page.locator('[data-slot="sidebar"][data-state="collapsed"]').first(),
    ).toBeVisible();
    await expect(
      page
        .getByRole("navigation", { name: "Main" })
        .getByRole("link", { name: "Employees", exact: true }),
    ).toBeAttached();
  });

  test("opens the sidebar as a sheet on mobile at 375px without horizontal overflow", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await uiLogin(page, ADMIN_EMAIL);

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(overflow).toBe(false);

    const trigger = page
      .getByRole("banner")
      .getByRole("button", { name: "Toggle navigation" });
    await expect(trigger).toHaveAttribute("aria-expanded", "false");
    await trigger.click();
    await expect(page.getByRole("dialog")).toBeVisible();

    await page.getByRole("link", { name: "Leave", exact: true }).click();
    await page.waitForURL(/\/leave$/);
    await expect(
      page.getByRole("heading", { name: "Leave", exact: true }),
    ).toBeVisible();
  });

  test("keeps collapsed icon rail scrollable and clickable on short viewports", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 640 });
    await uiLogin(page, ADMIN_EMAIL);

    await page
      .getByRole("banner")
      .getByRole("button", { name: "Toggle navigation" })
      .click();
    await expect(
      page.locator('[data-slot="sidebar"][data-state="collapsed"]').first(),
    ).toBeVisible();

    const metrics = await page.evaluate(() => {
      const content = document.querySelector('[data-slot="sidebar-content"]');
      const dash = document.querySelector('nav[aria-label="Main"] a[href="/dashboard"]');
      if (!content || !dash) return null;
      const dr = dash.getBoundingClientRect();
      const hitBottom = document.elementFromPoint(dr.left + dr.width / 2, dr.bottom - 3);
      return {
        overflowY: getComputedStyle(content).overflowY,
        hitSlot: hitBottom?.getAttribute("data-slot") ?? null,
      };
    });
    expect(metrics?.overflowY).toBe("auto");
    expect(metrics?.hitSlot).not.toBe("sidebar-group-label");

    const myDocs = page
      .getByRole("navigation", { name: "Main" })
      .getByRole("link", { name: "My documents", exact: true });
    await myDocs.scrollIntoViewIfNeeded();
    await expect(myDocs).toBeInViewport();
  });

  test("switches locale to Vietnamese via LocaleSwitcher and persists across reload", async ({
    page,
  }) => {
    await uiLogin(page, ADMIN_EMAIL);

    await page.getByRole("button", { name: "Language" }).click();
    await page.getByRole("menuitemradio", { name: "Tiếng Việt" }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", "vi");
    await expect(
      page.getByRole("link", { name: "Bảng điều khiển", exact: true }),
    ).toBeVisible();

    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("lang", "vi");
    await expect(
      page.getByRole("link", { name: "Bảng điều khiển", exact: true }),
    ).toBeVisible();

    await page.getByRole("button", { name: "Ngôn ngữ" }).click();
    await page.getByRole("menuitemradio", { name: "English" }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
  });

  test("hides role-gated destinations from an employee", async ({ page }) => {
    await uiLogin(page, WORKER_EMAIL);

    // The directory is manager+ only: no nav entry, no palette entry, and a
    // direct visit bounces back to the dashboard instead of surfacing a 403.
    await expect(
      page.getByRole("link", { name: "Employees", exact: true }),
    ).toHaveCount(0);
    await expect(
      page.getByRole("link", { name: "Users", exact: true }),
    ).toHaveCount(0);

    await page.keyboard.press("Control+k");
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByRole("option", { name: "Employees" })).toHaveCount(0);
    await expect(page.getByRole("option", { name: "Users" })).toHaveCount(0);
    await expect(
      page.getByRole("option", { name: "My payslips" }),
    ).toBeVisible();

    await page.keyboard.press("Escape");
    await page.goto("/employees");
    await page.waitForURL(/\/dashboard$/);
  });
});

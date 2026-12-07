import { expect, test } from "@playwright/test";

test.describe("TaskFlow critical user journeys", () => {
  test("landing page renders and navigates to login", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText(/TaskFlow/i).first()).toBeVisible();
    await page.getByRole("link", { name: /sign in|log in/i }).first().click();
    await expect(page).toHaveURL(/\/login/);
  });

  test("unauthenticated users are redirected from protected routes to login", async ({ page }) => {
    for (const route of ["/dashboard", "/projects", "/analytics", "/ai", "/platform-admin"]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/);
    }
  });

  test("register page validates invalid input", async ({ page }) => {
    await page.goto("/register");
    await page.getByRole("button", { name: /create account|sign up|register/i }).click();
    await expect(page.getByRole("alert").or(page.locator(".text-red-600")).first()).toBeVisible();
  });

  test("authenticated flow: login, navigate projects and AI assistant", async ({ page }) => {
    const email = process.env.E2E_USER_EMAIL;
    const password = process.env.E2E_USER_PASSWORD;
    test.skip(!email || !password, "Set E2E_USER_EMAIL and E2E_USER_PASSWORD to run full auth E2E.");

    await page.goto("/login");
    await page.getByLabel(/email/i).fill(email!);
    await page.getByLabel(/password/i).fill(password!);
    await page.getByRole("button", { name: /sign in|log in/i }).click();

    await expect(page).toHaveURL(/\/dashboard/);
    await page.getByRole("link", { name: /projects/i }).first().click();
    await expect(page).toHaveURL(/\/projects/);

    await page.getByRole("link", { name: /ai assistant/i }).first().click();
    await expect(page).toHaveURL(/\/ai/);
    await expect(page.getByRole("heading", { name: /ai assistant/i })).toBeVisible();
  });
});

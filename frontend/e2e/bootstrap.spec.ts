import { expect, test } from "@playwright/test";

test("the Compose frontend renders the live API status in English and German", async ({ page }) => {
  const statusRequest = page.waitForResponse(
    (response) => new URL(response.url()).pathname === "/api/v1/system/status",
  );
  await page.goto("/");
  const response = await statusRequest;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: "healthy", api_version: "v1" });
  await expect(page.getByText("API is ready (v1).")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");

  await page.getByRole("combobox", { name: "Language" }).selectOption("de");
  await expect(page.getByText("API ist bereit (v1).")).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Sprache" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "de");
});

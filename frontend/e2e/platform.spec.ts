import { randomBytes, randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("register, verify by email, sign in, enter a world and sign out", async ({
  page,
  request,
}) => {
  const mail = process.env.HT_ACCEPTANCE_MAIL;
  test.skip(!mail, "requires the isolated Compose acceptance overlay");
  const username = `test-${randomUUID().slice(0, 12)}`;
  const email = `${username}@example.test`;
  const password = randomBytes(24).toString("base64url");
  await page.goto("/");
  await page.getByRole("button", { name: "Register", exact: true }).click();
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Email address").fill(email);
  await page.getByRole("button", { name: "Register", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Verify registration" })).toBeVisible();

  async function mailboxCode(recipient: string): Promise<string> {
    let code = "";
    await expect
      .poll(async () => {
        const response = await request.get(
          `${mail}/api/v1/search?query=${encodeURIComponent(`to:${recipient}`)}`,
        );
        const inbox = (await response.json()) as { messages: { ID: string }[] };
        const id = inbox.messages[0]?.ID;
        if (id) {
          const message = await request.get(`${mail}/api/v1/message/${id}`);
          code = ((await message.json()) as { Text: string }).Text.trim();
        }
        return code.length;
      })
      .toBe(43);
    return code;
  }

  const code = await mailboxCode(email);
  await page.getByLabel("Verification code").fill(code);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Verify registration", exact: true }).click();
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Acceptance world", exact: true }).first().click();
  await expect(page.getByRole("status")).toContainText("Entered Acceptance world.");
  const simulation = page.getByRole("region", { name: "World simulation" });
  await expect(simulation.getByText("Technology year")).toBeVisible();
  await expect(simulation.getByText("Running", { exact: true })).toBeVisible();
  await page.getByRole("combobox", { name: "Language" }).selectOption("de");
  await expect(page.getByRole("heading", { name: "Welt auswählen" })).toBeVisible();
  await expect(page.getByRole("status")).toContainText("Acceptance world betreten.");
  await expect(page.getByRole("region", { name: "Weltsimulation" })).toContainText(
    "Technologiejahr",
  );
  await page.getByRole("button", { name: "Abmelden" }).click();
  await expect(page.getByRole("heading", { name: "Anmelden" })).toBeVisible();

  await page.getByRole("combobox", { name: "Sprache" }).selectOption("en");
  await page.getByRole("button", { name: "Register", exact: true }).click();
  const secondEmail = `retry-${randomUUID()}@example.test`;
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Email address").fill(secondEmail);
  await page.getByRole("button", { name: "Register", exact: true }).click();
  await page.getByLabel("Verification code").fill(await mailboxCode(secondEmail));
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Verify registration", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Choose a different username");
  const alternate = `test-${randomUUID().slice(0, 12)}`;
  await page.getByLabel("Different username (optional)").fill(alternate);
  await page.getByRole("button", { name: "Verify registration", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByLabel("Username").fill(alternate);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Choose a world" })).toBeVisible();
});

import { execFileSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

const seedAccounts = `
import json
import sys
from sqlalchemy import text
from app.db.session import engine
from app.platform.security import hash_password

with engine.begin() as conn:
    for account in json.load(sys.stdin):
        conn.execute(
            text("""INSERT INTO identity.accounts (username,email,password_hash,role,approved)
                    VALUES (:username,:email,:password,:role,true)"""),
            dict(username=account["username"], email=account["username"] + "@example.test",
                 password=hash_password(account["password"]), role=account["role"]),
        )
`;

test("players and administrators can complete world enrollment in the browser", async ({
  browser,
  baseURL,
}) => {
  const project = process.env.HT_PROXY_PROJECT;
  test.skip(!project, "requires a disposable Compose acceptance project");
  const account = (role: string) => ({
    username: `test-${randomUUID().slice(0, 12)}`,
    password: randomBytes(24).toString("base64url"),
    role,
  });
  const administrator = account("administrator");
  const player = account("player");
  const invitee = account("player");
  execFileSync(
    "docker",
    ["compose", "-p", project ?? "", "exec", "-T", "backend", "python", "-c", seedAccounts],
    {
      input: JSON.stringify([administrator, player, invitee]),
      timeout: 15_000,
    },
  );

  async function login(page: Page, credentials: typeof administrator): Promise<void> {
    await page.goto("/");
    await page.getByLabel("Username").fill(credentials.username);
    await page.getByLabel("Password", { exact: true }).fill(credentials.password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Choose a world" })).toBeVisible();
  }

  const adminPage = await browser.newPage({ baseURL });
  const playerPage = await browser.newPage({ baseURL });
  const invitePage = await browser.newPage({ baseURL });
  await login(adminPage, administrator);
  await adminPage.getByRole("button", { name: "Manage worlds" }).click();
  await login(playerPage, player);
  await adminPage.getByLabel("World visibility").selectOption("open");
  const suffix = randomUUID().slice(0, 8);
  const world = `Approval ${suffix}`;
  for (const [mode, name] of [
    ["invitation", `Invitation ${suffix}`],
    ["closed", `Closed ${suffix}`],
    ["approval", world],
  ]) {
    await adminPage.getByLabel("World name").fill(name);
    await adminPage.getByLabel("Starting technology year").fill("1998");
    await adminPage.getByLabel("Initial enrollment policy").selectOption(mode);
    const created = adminPage.waitForResponse(
      (response) =>
        response.url().endsWith("/api/v1/admin/worlds") && response.request().method() === "POST",
    );
    await adminPage.getByRole("button", { name: "Create world" }).click();
    const response = await created;
    expect(response.status()).toBe(201);
    const initial = (await response.json()) as { id: string; enrollment: string };
    expect(initial.enrollment).toBe(mode);
    const clock = await adminPage.request.get(`/api/v1/admin/worlds/${initial.id}/simulation`);
    expect(clock.ok()).toBe(true);
    expect(await clock.json()).toMatchObject({
      technology_year: 1998,
      technology_release_year: 1998,
    });
    const firstView = await playerPage.request.get("/api/v1/worlds");
    expect(await firstView.json()).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: initial.id, enrollment: mode, can_enter: false }),
      ]),
    );
    await expect(adminPage.getByRole("status")).toContainText("Changes saved.");
  }
  await playerPage.reload();
  const choice = playerPage.getByRole("listitem").filter({ hasText: world });
  await choice.getByRole("button", { name: "Apply for membership" }).click();
  await expect(choice).toContainText("Application pending");
  await adminPage.getByRole("button", { name: "Refresh enrollment" }).click();
  await adminPage.getByRole("button", { name: "Approve application" }).click();
  await expect(adminPage.getByRole("listitem").filter({ hasText: player.username })).toContainText(
    "Approved",
  );
  await playerPage.reload();
  await choice.getByRole("button", { name: world }).click();
  await expect(playerPage.getByRole("status")).toContainText(`Entered ${world}.`);

  await adminPage
    .getByRole("combobox", { name: "Enrollment policy", exact: true })
    .selectOption("invitation");
  await adminPage.getByRole("button", { name: "Save enrollment policy" }).click();
  await adminPage.getByLabel("Invitee username").fill(invitee.username);
  await adminPage.getByRole("button", { name: "Create invitation" }).click();
  await expect(adminPage.getByText(invitee.username, { exact: false })).toBeVisible();
  await login(invitePage, invitee);
  const inviteChoice = invitePage.getByRole("listitem").filter({ hasText: world });
  await inviteChoice.getByRole("button", { name: "Accept invitation" }).click();
  await expect(inviteChoice.getByRole("button", { name: world })).toBeVisible();

  await adminPage
    .getByRole("combobox", { name: "Enrollment policy", exact: true })
    .selectOption("closed");
  await adminPage.getByRole("button", { name: "Save enrollment policy" }).click();
  await expect(adminPage.getByRole("status")).toContainText("Changes saved.");
  await playerPage.reload();
  await playerPage.getByRole("combobox", { name: "Language" }).selectOption("de");
  await choice.getByRole("button", { name: world }).click();
  await expect(playerPage.getByRole("status")).toContainText(`${world} betreten.`);
});

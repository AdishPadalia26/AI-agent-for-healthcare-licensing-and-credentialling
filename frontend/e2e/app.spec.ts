import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

const samples = path.resolve(__dirname, "../../samples");
const password = "e2e-password-123";

async function signUp(page: Page, email: string) {
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByLabel("Confirm password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/home");
}

async function startJob(page: Page) {
  await page.goto("/upload");
  await page.getByLabel("Provider document").setInputFiles(path.join(samples, "cvs/generated_cv_1.pdf"));
  await page.getByLabel("Fillable PDF form").setInputFiles(path.join(samples, "forms/weehope_tx_application.pdf"));
  await page.getByRole("button", { name: "Start extraction" }).click();
  await expect(page.getByRole("heading", { name: "Filled Form" })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/Page 1 of 17/)).toBeVisible({ timeout: 30_000 });
}

test("protected pages redirect to login", async ({ page }) => {
  await page.goto("/history");
  await expect(page).toHaveURL(/\/login/);
});

test("anonymous API access is rejected", async ({ request }) => {
  expect((await request.get("/api/backend/jobs")).status()).toBe(401);
  expect((await request.get("/api/upload?fileName=a.pdf&fileType=application/pdf")).status()).toBe(401);
});

test("wrong password shows an error", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Invalid email or password")).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
});

test("upload validates file types", async ({ page }) => {
  await signUp(page, `validate-${Date.now()}@example.com`);
  await page.goto("/upload");
  await page.getByLabel("Fillable PDF form").setInputFiles({ name: "note.txt", mimeType: "text/plain", buffer: Buffer.from("x") });
  await expect(page.getByText("The form must be a PDF file.")).toBeVisible();
  await page.getByRole("button", { name: "Start extraction" }).click();
  await expect(page.getByText("Choose both a provider document")).toBeVisible();
});

test("upload, review, download, admin approval", async ({ browser }) => {
  const stamp = Date.now();
  const applicantContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await applicantContext.newPage();
  const consoleErrors: string[] = [];
  page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
  await signUp(page, `applicant-${stamp}@example.com`);

  await page.goto("/upload");
  await expect(page.getByRole("heading", { name: /E2E Tester/ })).toBeVisible();
  await startJob(page);
  await expect(page.locator(".react-pdf__Page canvas")).toBeVisible();
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.locator("button.field-box").first()).toBeVisible({ timeout: 30_000 });

  await page.getByRole("tab", { name: /^Blank/ }).click();
  const specialty = page.getByLabel("Specialty", { exact: true });
  await specialty.fill("Neurology");
  await expect(page.locator('button.field-box[data-active="true"]')).toBeVisible();
  // A confirmed value shows on the page straight away, before the PDF is regenerated.
  await expect(page.locator('button.field-box[data-active="true"] .field-preview')).toHaveText("Neurology");
  await page.getByRole("button", { name: "Save & Submit" }).click();
  await expect(page.getByText("The PDF now includes your confirmed values")).toBeVisible({ timeout: 30_000 });

  const download = page.waitForEvent("download");
  await page.getByLabel("Download PDF").click();
  expect((await download).suggestedFilename()).toBe("filled_form.pdf");

  await page.goto("/history");
  await expect(page.getByRole("cell", { name: "Awaiting admin" })).toBeVisible();
  expect(consoleErrors.filter((e) => /hydrat|<html>/i.test(e))).toEqual([]);

  const adminContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const admin = await adminContext.newPage();
  await signUp(admin, "e2e-admin@example.com").catch(async () => {
    await admin.goto("/login");
    await admin.getByLabel("Email").fill("e2e-admin@example.com");
    await admin.getByLabel("Password").fill(password);
    await admin.getByRole("button", { name: "Sign in" }).click();
    await admin.waitForURL("**/home");
  });
  await admin.goto("/admin");
  const row = admin.getByRole("row", { name: new RegExp(`applicant-${stamp}`) });
  await row.getByRole("button", { name: "Review" }).click();

  const drawer = admin.getByRole("dialog");
  await drawer.getByLabel("Reject").check();
  await drawer.getByRole("button", { name: "Submit decision" }).click();
  await expect(drawer.getByText("A note is required when rejecting.")).toBeVisible();
  await drawer.getByLabel("Approve").check();
  await drawer.getByRole("button", { name: "Submit decision" }).click();
  await expect(row).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("cell", { name: "Approved" })).toBeVisible();

  await page.getByRole("button", { name: "Delete" }).click();
  const confirm = page.getByRole("dialog");
  await expect(confirm.getByText("cannot be undone")).toBeVisible();
  await confirm.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("cell", { name: "Approved" })).toBeVisible();

  await page.getByRole("button", { name: "User menu" }).click();
  await page.getByRole("button", { name: "Logout" }).click();
  await page.waitForURL("http://localhost:3000/");
  await page.goto("/upload");
  await expect(page).toHaveURL(/\/login/);
});

test("non-admin cannot use the admin dashboard", async ({ page }) => {
  await signUp(page, `plain-${Date.now()}@example.com`);
  await page.goto("/admin");
  await expect(page.getByText("You do not have admin access.")).toBeVisible();
});

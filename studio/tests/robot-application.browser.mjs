// Browser interaction regression with explicit API fixtures. Native execution is tested separately.
import assert from "node:assert/strict";
import { chromium } from "playwright";
const base = process.env.ROBOGOGOGO_GUI_BASE_URL ?? "http://127.0.0.1:8766";
const browser = await chromium.launch({
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  const errors = [],
    sent = [];
  let generation = 0,
    pauses = 0,
    closes = 0;
  const messages = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("**/api/workbench/robot**", async (route) => {
    const request = route.request(),
      path = new URL(request.url()).pathname;
    let value;
    if (path.endsWith("/robot"))
      value = { policy_note: "SmolVLA · CPU", cuda_available: false };
    else if (path.endsWith("/start"))
      value = { session: String(++generation).padStart(32, "0") };
    else if (path.endsWith("/instructions")) {
      const body = request.postDataJSON();
      sent.push(body);
      messages.push({
        id: String(messages.length),
        instruction: body.instruction,
        status: "running",
      });
      value = { session: body.session };
    } else if (path.endsWith("/pause")) {
      pauses++;
      value = {};
    } else if (path.endsWith("/close")) {
      closes++;
      value = {};
    } else
      value = {
        session: String(generation).padStart(32, "0"),
        job_status: "running",
        error: null,
        policy: { recipe: "smolvla-libero", device: "cpu" },
        application: { phase: pauses ? "paused" : "running" },
        messages,
      };
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(value),
    });
  });
  await page.route("**/api/workbench/jobs/*/scene", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ available: false }),
    }),
  );
  await page.goto(base + "/");
  await page
    .getByRole("heading", { name: "Panda instructions.", exact: true })
    .waitFor();
  const box = page.getByRole("textbox", {
    name: "Tell the robot what to do",
    exact: true,
  });
  await box.fill("Lift the blue block.");
  await page.waitForFunction(() =>
    [...document.querySelectorAll("button")].some(
      (button) => button.textContent === "Send instruction" && !button.disabled,
    ),
  );
  await box.press("Enter");
  await page
    .getByRole("log", { name: "Instruction history" })
    .getByText("Lift the blue block.", { exact: false })
    .waitFor();
  await box.fill("Place it on the table.");
  await page
    .getByRole("button", { name: "Send instruction", exact: true })
    .click();
  await page
    .getByRole("log", { name: "Instruction history" })
    .getByText("Place it on the table.", { exact: false })
    .waitFor();
  assert.equal(sent.length, 2);
  assert.equal(sent[0].instruction, "Lift the blue block.");
  assert.equal(sent[0].session, sent[1].session);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await page.getByText("Pause requested.", { exact: false }).waitFor();
  assert.equal(pauses, 1);
  await page.getByRole("button", { name: "Reset scene", exact: true }).click();
  await page.waitForFunction(() =>
    [...document.querySelectorAll("button")].some(
      (button) => button.textContent === "Reset scene" && !button.disabled,
    ),
  );
  assert.equal(closes, 1);
  assert.equal(generation, 2);
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    ),
    false,
  );
  assert.deepEqual(errors, []);
  await page.screenshot({
    path:
      process.env.ROBOGOGOGO_TEST_SCREENSHOT ??
      "/tmp/robogogogo-chat-mobile.png",
    fullPage: true,
  });
  console.log(
    "Instruction-box browser interactions passed with API fixtures: raw text, same-session follow-up, pause, explicit reset and mobile layout.",
  );
} finally {
  await browser.close();
}

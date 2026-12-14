import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { chromium } from "playwright";

const base = process.env.ROBOGOGOGO_GUI_BASE_URL;
assert(base, "Set a disposable local application URL");
const output =
  process.env.ROBOGOGOGO_TEST_OUTPUT ??
  "../runs/application-browser/report.json";
await mkdir(dirname(output), { recursive: true });
const browser = await chromium.launch({
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1050 } });
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
try {
  await page.goto(base + "/");
  await page
    .getByRole("heading", { name: "Tell the toy car what to do." })
    .waitFor();
  await page.waitForFunction(
    () => !document.getElementById("run-instruction").disabled,
  );
  assert.equal(
    await page.locator("#advanced-learning").evaluate((e) => e.open),
    false,
  );
  assert.match(
    await page.locator("#live-policy").textContent(),
    /Trained starter/,
  );
  await page.locator("#instruction").fill("Go to the red ball");
  const [command] = await Promise.all([
    page.waitForResponse(
      (r) =>
        r.url().endsWith("/instruction") && r.request().method() === "POST",
    ),
    page.getByRole("button", { name: "Run instruction", exact: true }).click(),
  ]);
  assert.equal((await command.json()).running, true);
  await page.waitForFunction(() => appSession.frame.step >= 5);
  const moving = await page.evaluate(() => appSession.frame.position);
  assert(moving[0] > 0.05);
  const [stopped] = await Promise.all([
    page.waitForResponse(
      (r) =>
        r.url().endsWith("/instruction") && r.request().method() === "POST",
    ),
    page.locator("#stop-car").click(),
  ]);
  const halt = await stopped.json();
  assert.equal(halt.running, false);
  assert.equal(halt.status, "stopped");
  const extra = await page.request.post(
    base + `/api/car/sessions/${halt.id}/step`,
    { data: {} },
  );
  assert.deepEqual((await extra.json()).frame.position, halt.frame.position);
  await page.locator("#instruction").fill("fly to the moon");
  await page.locator("#run-instruction").click();
  await page.waitForFunction(
    () => appSession.status === "unsupported_instruction",
  );
  await page.locator("#reset-car").click();
  await page.waitForFunction(() => appSession?.frame.step === 0);
  await page.locator("#instruction").fill("Approach the red ball");
  await page.locator("#run-instruction").click();
  await page.waitForFunction(() => appSession.status === "success", null, {
    timeout: 30000,
  });
  assert.equal(await page.evaluate(() => appSession.success), true);
  const [recording] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("link", { name: "Download this attempt", exact: true })
      .click(),
  ]);
  assert.equal(recording.suggestedFilename(), "toy-car-episode.zip");
  const state = await page.evaluate(() => ({
    status: appSession.status,
    steps: appSession.frame.step,
    policy: appSession.policy,
  }));
  await page.screenshot({
    path: dirname(output) + "/desktop.png",
    fullPage: true,
  });
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  }
  await page.screenshot({
    path: dirname(output) + "/mobile.png",
    fullPage: true,
  });
  assert.deepEqual(errors, []);
  await writeFile(
    output,
    JSON.stringify(
      {
        status: "passed",
        checks: [
          "opens without training",
          "instruction moves car",
          "stop halts simulation",
          "unknown instruction stops",
          "reset",
          "native arrival",
          "recording download",
          "desktop/mobile",
        ],
        state,
        errors,
      },
      null,
      2,
    ) + "\n",
  );
  console.log("Instruction-driven application passed:", output);
} finally {
  await browser.close();
}

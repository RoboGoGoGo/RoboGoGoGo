// Run against a disposable real server; this starts CPU learning unless skipped.
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { chromium } from "playwright";

const base = process.env.ROBOGOGOGO_GUI_BASE_URL;
assert(base, "Set ROBOGOGOGO_GUI_BASE_URL to a disposable local app");
const output =
  process.env.ROBOGOGOGO_TEST_OUTPUT ?? "../runs/car-browser/report.json";
await mkdir(dirname(output), { recursive: true });
const browser = await chromium.launch({
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({
  viewport: { width: 1440, height: 1100 },
  reducedMotion: "reduce",
});
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
try {
  await page.goto(base + "/");
  await page
    .getByRole("heading", { name: "Tell the toy car what to do." })
    .waitFor();
  assert.equal(new URL(page.url()).pathname, "/car/");
  await page
    .locator("#advanced-learning")
    .evaluate((element) => (element.open = true));
  if (!process.env.ROBOGOGOGO_CAR_SKIP_TRAIN) {
    const previous = await page.locator("#runs").inputValue();
    await page
      .getByRole("button", { name: "Train a new policy", exact: true })
      .click();
    await page.waitForFunction((previous) => {
      const current = document.getElementById("runs").value;
      return current && current !== previous;
    }, previous);
  }
  await page
    .getByRole("button", { name: "Test trained policy", exact: true })
    .waitFor();
  await page.waitForFunction(
    () => !document.getElementById("test").disabled,
    null,
    { timeout: 240000 },
  );
  const identity = await page.locator("#runs").inputValue();
  const runResponse = await page.request.get(
    base + "/api/car/runs/" + identity,
  );
  assert(runResponse.ok());
  const run = await runResponse.json();
  assert.equal(run.status, "completed", run.error);
  assert.equal(run.request.environment.backend, "car");
  assert(run.final_evaluation.successes > run.baseline_evaluation.successes);
  assert.equal(run.final_evaluation.trials, 10);
  assert.equal(
    await page.locator("#before").textContent(),
    `${run.baseline_evaluation.successes}/10`,
  );
  assert.equal(
    await page.locator("#after").textContent(),
    `${run.final_evaluation.successes}/10`,
  );
  const tested = [];
  for (const seed of [300000, 300001]) {
    await page.locator("#test-seed").fill(String(seed));
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.url().endsWith("/api/car/test") && r.request().method() === "POST",
      ),
      page
        .getByRole("button", { name: "Test trained policy", exact: true })
        .click(),
    ]);
    assert(response.ok(), await response.text());
    const result = await response.json();
    assert.equal(result.seed, seed);
    assert.equal(result.success, true);
    await page
      .getByText("Success — approached and stopped.", { exact: false })
      .waitFor();
    const recording = await page.request.get(
      base + "/api/car/tests/" + result.id + "/recording",
    );
    assert(recording.ok());
    assert((await recording.body()).length > 1000);
    tested.push({
      seed,
      success: result.success,
      steps: result.steps,
      policy_sha256: result.policy_sha256,
    });
  }
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("link", { name: "Download trained policy", exact: true })
      .click(),
  ]);
  const policy = JSON.parse(await readFile(await download.path(), "utf8"));
  assert.equal(policy.policy_sha256, tested[0].policy_sha256);
  assert.equal(policy.schema, "robogogogo-car-policy-v1");
  const [toyDownload] = await Promise.all([
    page.waitForEvent("download"),
    page
      .getByRole("link", {
        name: "Download voice-and-camera toy kit",
        exact: true,
      })
      .click(),
  ]);
  assert.equal(toyDownload.suggestedFilename(), "robogogogo-toy.zip");
  assert((await readFile(await toyDownload.path())).length > 1000);
  await page.screenshot({
    path: dirname(output) + "/desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await page.waitForFunction(() => !document.getElementById("test").disabled);
  assert.equal(await page.locator("#runs").inputValue(), identity);
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.screenshot({
    path: dirname(output) + "/mobile.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 320, height: 700 });
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  assert.deepEqual(errors, []);
  await writeFile(
    output,
    JSON.stringify(
      {
        status: "passed",
        run: identity,
        before: run.baseline_evaluation.successes,
        after: run.final_evaluation.successes,
        evaluation_trials: run.final_evaluation.trials,
        tested,
        policy_sha256: policy.policy_sha256,
        viewports: [1440, 390, 320],
        browser_errors: errors,
      },
      null,
      2,
    ) + "\n",
  );
  console.log("Car browser workflow passed:", output);
} finally {
  await browser.close();
}

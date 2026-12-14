// Run against a local workbench; this check does not launch a model or training job.
import assert from "node:assert/strict";
import { chromium } from "playwright";
const base = process.env.ROBOGOGOGO_GUI_BASE_URL ?? "http://127.0.0.1:8765";
const browser = await chromium.launch({
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1050 },
  });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(base + "/examples/");
  await page
    .getByRole("heading", { name: "Run π0.5 with Panda", exact: true })
    .waitFor();
  await page
    .getByRole("link", { name: "Open Panda simulation", exact: true })
    .waitFor();
  const catalog = await (
    await page.request.get(base + "/api/workbench/catalog")
  ).json();
  assert.equal(catalog.presets.length, 40);
  assert.deepEqual(
    [...new Set(catalog.presets.flatMap((p) => p.config.robots))],
    ["Panda"],
  );
  assert.deepEqual(
    [...new Set(catalog.presets.map((p) => p.config.backend))],
    ["libero"],
  );
  assert.equal(catalog.templates[0].id, "pi05-libero");
  await page.goto(base + "/simulators/");
  await page.getByText("40 tasks shown", { exact: true }).waitFor();
  await page
    .getByRole("combobox", { name: "LIBERO suite" })
    .selectOption("libero_goal");
  await page.getByText("10 tasks shown", { exact: true }).waitFor();
  await page.getByRole("textbox", { name: "Search tasks" }).fill("drawer");
  await page.getByText("2 tasks shown", { exact: true }).waitFor();
  const recommendation = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/workbench/recommendations") &&
      r.request().method() === "POST",
  );
  await page
    .getByRole("link", { name: "Open task", exact: true })
    .first()
    .click();
  const response = await recommendation;
  assert.equal(response.status(), 200);
  const recommended = (await response.json()).options.find(
    (o) => o.recommended,
  );
  assert.equal(recommended.id, "pi05-libero");
  assert.equal(
    recommended.graph.nodes.find((n) => n.type === "task").parameters.config
      .task,
    "libero_goal/0",
  );
  await page
    .getByRole("combobox", { name: "Robot task and policy", exact: true })
    .waitFor();
  await page.goto(base + "/simulate/?template=sb3-panda-push");
  await page
    .getByRole("combobox", { name: "Robot task and policy", exact: true })
    .waitFor();
  await page
    .getByRole("heading", {
      name: "Choose a task. Watch the robot.",
      exact: true,
    })
    .waitFor();
  await page.waitForFunction(() =>
    [...document.querySelectorAll("button")].some(
      (button) => button.textContent === "Run simulation" && !button.disabled,
    ),
  );
  assert.equal(
    (await page.getByRole("alert").allTextContents()).filter((text) =>
      text.trim(),
    ).length,
    0,
    "Historical starter did not reopen",
  );
  await page.goto(base + "/train/");
  await page
    .getByRole("heading", { name: "Fine-tune a Panda policy.", exact: true })
    .waitFor();
  await page.getByText(/1,693 demonstrations across 40 tasks/).waitFor();
  assert.match(
    await page.locator("main").innerText(),
    /does not launch a training job/,
  );
  assert.match(await page.locator("main").innerText(), /--recipe pi05-libero/);
  await page.goto(base + "/datasets/");
  await page
    .getByRole("region", { name: "Selected Panda dataset" })
    .getByText(/1,693 demonstrations across 40 Panda tasks/)
    .waitFor();
  await page.goto(base + "/models/");
  await page
    .getByRole("checkbox", {
      name: "Show historical policies from other setups",
    })
    .waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base + "/simulators/");
  await page.getByText("40 tasks shown", { exact: true }).waitFor();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > innerWidth,
  );
  assert.equal(overflow, false, "Mobile tasks page overflows horizontally");
  assert.deepEqual(errors, []);
  console.log(
    "Panda/LIBERO browser flow passed: default policy, 40 tasks, task filtering, recommendations, training/data pages and mobile layout.",
  );
} finally {
  await browser.close();
}

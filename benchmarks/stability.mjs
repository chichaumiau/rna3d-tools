import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { inspected, launch, url } from "../tests/browser-support.mjs";

const browser = await launch();
try {
  const page = await browser.newPage({viewport: {width: 1100, height: 780}});
  await page.goto(url);
  await page.locator('#viewport[data-ready="true"]').waitFor();
  await page.locator('[data-residue="A:3"] circle').click();
  const expected = await inspected(page);
  for (let i = 0; i < 100; i += 1) {
    // Use browser keyboard input so each iteration is a real viewport event.
    await page.locator("#viewport").focus();
    await page.keyboard.press("=");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("0");
    const actual = await inspected(page);
    assert.deepEqual(actual, expected);
  }
  const digest = createHash("sha256").update(JSON.stringify(expected)).digest("hex");
  console.log(JSON.stringify({passed: 100, drawing: "1EHZ", digest}));
} finally {
  await browser.close();
}

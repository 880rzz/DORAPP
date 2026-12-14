import assert from "node:assert/strict";
import fs from "node:fs/promises";
import { chromium } from "playwright";

const base = process.env.DORAPP_TEST_BASE || "http://127.0.0.1:4173";
const event = (await fs.readdir("esemenyek")).filter(name => name.endsWith(".html")).sort()[0];
const reading = "rgb(251, 249, 244)";
const contextColor = "rgb(238, 241, 235)";
const directory = "rgb(240, 235, 225)";
const browser = await chromium.launch({
  headless: true,
  ...(process.env.DORAPP_CHROMIUM_EXECUTABLE
    ? { executablePath: process.env.DORAPP_CHROMIUM_EXECUTABLE, args: ["--no-sandbox"] }
    : {}),
});
const context = await browser.newContext();
await context.addInitScript(() => localStorage.setItem("dorapp_analytics_consent", "denied"));
const page = await context.newPage();

async function visit(route) {
  const response = await page.goto(base + route, { waitUntil: "domcontentloaded" });
  assert.equal(response.status(), 200, route);
}
const background = locator => locator.evaluate(node => getComputedStyle(node).backgroundColor);

try {
  for (const width of [320, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await visit("/index.html");
    for (const [id, section, color] of [
      ["directoryBrowse", "szervezetek", directory],
      ["calendarBrowse", "programnaptar", contextColor],
    ]) {
      const details = page.locator("#" + id);
      const summary = details.locator("summary").first();
      const content = details.locator("#" + section);
      assert.equal(await content.isVisible(), false, id + ": initially closed");
      const closed = await background(summary);
      await summary.focus();
      await page.keyboard.press("Enter");
      assert.equal(await content.isVisible(), true, id + ": opens via keyboard");
      assert.equal(await background(content), color, id + ": open panel");
      assert.equal(await background(summary), closed, id + ": unchanged trigger");
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
        id + ": no page-wide overflow at " + width);
      await page.keyboard.press("Enter");
      assert.equal(await content.isVisible(), false, id + ": closes via keyboard");
    }

    for (const route of ["/countries/at/", "/countries/ch/"]) {
      await visit(route);
      for (const [id, color] of [
        ["terkep", reading], ["kozossegek", directory],
        ["oktatas", reading], ["programok", contextColor],
      ]) {
        assert.equal(await background(page.locator("main > #" + id)), color, route + id);
      }
    }

    for (const route of [
      "/szervezetek/becsi-magyar-iskola.html", "/countries/at/organizations/becsi-magyar-iskola.html",
      "/oktatas/abis-linz-hungarian.html", "/kategoriak/csalad.html", "/tartomanyok/wien.html",
      "/forrasok.html", "/adatminoseg.html", "/impresszum.html", "/wikipedia/",
      ...(event ? ["/esemenyek/" + encodeURIComponent(event)] : []),
    ]) {
      await visit(route);
      const panels = page.locator("main > section.section:not(.directory-search,[hidden])");
      assert.ok(await panels.count(), route + ": chapters found");
      const colors = await panels.evaluateAll(nodes => nodes.map(node => getComputedStyle(node).backgroundColor));
      colors.forEach((color, i) => assert.equal(color, i % 2 ? contextColor : reading, route + ": chapter " + i));
    }
  }
  console.log("Verified closed/open directory, country roles and reading chapters at mobile and desktop widths.");
} finally {
  await browser.close();
}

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
  const footer = page.locator("footer");
  const links = footer.locator(".footer-nav a");
  const paths = await links.evaluateAll(nodes => nodes.map(node => new URL(node.href).pathname + new URL(node.href).hash));
  assert.equal(paths.filter(path => path === "/impresszum.html").length, 1, route + ": imprint");
  assert.equal(paths.filter(path => path === "/impresszum.html#adatvedelem").length, 1, route + ": privacy");
  assert.ok(!(await footer.innerText()).includes("079797621"), route + ": no repeated legal details");
  if (route !== "/wikipedia/") {
    assert.equal(await footer.getByRole("button", { name: "Adatvédelmi beállítások" }).count(), 1,
      route + ": consent preferences remain available");
  }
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
      for (const selector of [".country-map-legend", "#countryMapSummary"]) {
        const cell = page.locator(selector);
        const metrics = await cell.evaluate(node => {
          const css = getComputedStyle(node);
          return [css.paddingInlineStart, css.paddingInlineEnd, css.paddingBlockStart, css.paddingBlockEnd].map(parseFloat);
        });
        assert.ok(metrics.every(value => value >= 12), route + selector + ": readable cell inset");
      }
    }

    for (const route of [
      "/szervezetek/becsi-magyar-iskola.html", "/countries/at/organizations/becsi-magyar-iskola.html",
      "/oktatas/abis-linz-hungarian.html", "/kategoriak/csalad.html", "/tartomanyok/wien.html",
      "/forrasok.html", "/adatminoseg.html", "/impresszum.html", "/wikipedia/",
      ...(event ? ["/esemenyek/" + encodeURIComponent(event)] : []),
    ]) {
      await visit(route);
      if (route === "/countries/at/organizations/becsi-magyar-iskola.html") {
        assert.equal(await page.locator('footer a[href="/countries/at/"]').count(), 1,
          "parent country route stays available");
      }
      if (route === "/impresszum.html") {
        for (const marker of ["079797621", "+43 1 532 60 48", "office@magyariskola.at", "Be Smart Kids Club"]) {
          assert.ok((await page.locator("main").innerText()).includes(marker), "imprint retains " + marker);
        }
        const settings = page.locator("footer").getByRole("button", { name: "Adatvédelmi beállítások" });
        await settings.focus();
        await page.keyboard.press("Enter");
        const dialog = page.getByRole("dialog", { name: "Analitikai sütik beállítása" });
        assert.equal(await dialog.isVisible(), true, "footer privacy control operates with keyboard");
        await dialog.getByRole("button", {name: "Csak szükséges"}).click();
      }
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

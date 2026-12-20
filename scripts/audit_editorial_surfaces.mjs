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

async function verifyWhatsAppDock(route, width) {
  await visit(route);
  const dock = page.getByRole("link", { name: "Írj nekünk WhatsAppon" });
  assert.equal(await dock.count(), 1, route + ": single shortcut");
  assert.match(await dock.getAttribute("href"), /^https:\/\/wa\.me\//, route + ": WhatsApp destination");
  const snapshots = await dock.evaluate(async node => {
    const footer = document.querySelector("footer");
    const footerY = footer.getBoundingClientRect().top + scrollY;
    const points = [0, Math.max(0, footerY - innerHeight + 64), document.scrollingElement.scrollHeight];
    const results = [];
    for (const top of points) {
      window.scrollTo({ top, behavior: "instant" });
      await new Promise(resolve => requestAnimationFrame(resolve));
      const button = node.getBoundingClientRect();
      const bounds = footer.getBoundingClientRect();
      results.push({
        gap: bounds.top - button.bottom, top: button.top, bottom: button.bottom,
        left: button.left, right: button.right, height: button.height, width: button.width,
        viewportHeight: innerHeight, viewportWidth: innerWidth, footerVisible: bounds.top < innerHeight,
      });
    }
    return results;
  });
  assert.equal(snapshots.at(-1).footerVisible, true, route + ": tested with footer in view");
  for (const point of snapshots) {
    assert.ok(point.gap >= 8, route + " " + width + "px: shortcut clears footer");
    assert.ok(point.width >= 44 && point.height >= 44, route + ": touch target");
    assert.ok(point.top >= 0 && point.bottom <= point.viewportHeight
      && point.left >= 0 && point.right <= point.viewportWidth, route + ": remains reachable");
  }
  await dock.focus();
  assert.ok(await dock.evaluate(node => node.tabIndex === 0 && document.activeElement === node),
    route + ": shortcut remains keyboard focusable");
}

async function verifyStableMobileHeader(route) {
  const viewport = { width: 390, height: 844 };
  const enabled = await browser.newContext({ viewport, isMobile: true, hasTouch: true });
  const disabled = await browser.newContext({ viewport, isMobile: true, hasTouch: true, javaScriptEnabled: false });
  try {
    const mobile = await enabled.newPage();
    let before;
    await mobile.route("**/ui.js?*", async request => {
      try {
        await mobile.waitForFunction(() => document.querySelector("main")
          && [...document.styleSheets].some(sheet => sheet.href?.includes("/design-editorial.css")), null, { timeout: 5000 });
        before = await mobile.locator("main").evaluate(node => node.getBoundingClientRect().top);
      } finally {
        await request.continue();
      }
    });
    const response = await mobile.goto(base + route, { waitUntil: "load" });
    assert.equal(response.status(), 200, route);
    const after = await mobile.locator("main").evaluate(node => node.getBoundingClientRect().top);
    assert.ok(Number.isFinite(before), route + ": measured pre-enhancement layout");
    assert.ok(Math.abs(before - after) <= 2, route + ": navigation must not shift content at startup");
    assert.equal(await mobile.locator(".navrow .menu-toggle").count(), 1, route + ": enhanced menu");
    const noScript = await disabled.newPage();
    await noScript.goto(base + route, { waitUntil: "load" });
    assert.equal(await noScript.locator(".navrow nav a").first().isVisible(), true,
      route + ": navigation remains visible without JavaScript");
  } finally {
    await enabled.close();
    await disabled.close();
  }
}

try {
  for (const route of ["/index.html", "/countries/at/"]) await verifyStableMobileHeader(route);
  for (const width of [320, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const route of ["/index.html", "/countries/at/", "/countries/at/organizations/becsi-magyar-iskola.html"]) {
      await verifyWhatsAppDock(route, width);
    }
    await visit("/index.html");
    const help = page.getByRole("button", { name: "Súgó: hogyan működik a DÖR?" });
    await help.focus();
    await page.keyboard.press("Enter");
    const guide = page.getByRole("dialog", { name: "Hogyan működik a DÖR?" });
    assert.equal(await guide.isVisible(), true, "navigation guide is reachable by keyboard");
    const focusAfterClose = await page.evaluate(async () => {
      const dialog = document.querySelector(".site-guide-dialog");
      const next = document.querySelector(".submission-trigger");
      const closed = new Promise(resolve => dialog.addEventListener("close", resolve, {once:true}));
      dialog.close();
      next.focus();
      await closed;
      return document.activeElement === next;
    });
    assert.equal(focusAfterClose,true,"closing help must not steal focus from the visitor's next control");
    await help.press("Enter");
    await guide.getByRole("link", { name: "Fejlesztési terv", exact: true }).click();
    assert.equal(new URL(page.url()).pathname, "/fejlesztesi-terv.html", "roadmap from guide");
    assert.equal(await page.getByRole("heading", { name: "Fejlesztési terv", level: 1 }).count(), 1);
    const roadmap = page.locator("main");
    for (const [label, href] of [
      ["Kipróbálom", "/#kereses"], ["Adatot javítok", "#adatjavitas"],
      ["Tudást megosztok", "#tudasmegosztas"], ["Adatot használok", "/open-data/"],
    ]) {
      assert.equal(await roadmap.getByRole("link", { name: label, exact: true }).getAttribute("href"), href);
    }
    await roadmap.getByRole("link", { name: "Adatot javítok", exact: true }).click();
    assert.equal(new URL(page.url()).hash, "#adatjavitas", "jump to feedback details");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
      "public roadmap has no horizontal overflow at " + width);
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
      "/forrasok.html", "/fejlesztesi-terv.html", "/adatminoseg.html", "/impresszum.html", "/wikipedia/",
      ...(event ? ["/esemenyek/" + encodeURIComponent(event)] : []),
    ]) {
      await visit(route);
      if (route === "/countries/at/organizations/becsi-magyar-iskola.html") {
        assert.equal(await page.locator('footer a[href="/countries/at/"]').count(), 1,
          "parent country route stays available");
      }
      if (route === "/impresszum.html") {
        for (const marker of ["Ungarischer Kunst und Kultur Verein • Wien", "alapítás alatt", "Bánhalmi Norbert és Hierholcz Anna", "dor@ukkv.at", "office@magyariskola.at", "Be Smart Kids Club"]) {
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
  // Check visible paint, not merely the presence of the stylesheet.
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const [route, panel, subheading] of [
      ["/index.html", ".community-band", "#communityTitle"],
      ["/countries/at/", "main > #kozossegek", "main > #kozossegek h2"],
      ["/countries/nl/", "main > #oktatas", "main > #oktatas h2"],
      ["/countries/us/", "main > #programok", "main > #programok h2"],
      ["/countries/us/education/arany-janos-hungarian-school-new-york.html", "main > .section", "main > .section h2"],
      ["/fejlesztesi-terv.html", "main > .section", "main > .section h2"],
      ["/bekuldes/", ".dor-submit-sheet", ".dor-submit-sheet h2"],
    ]) {
      const response = await page.goto(base + route, { waitUntil: "domcontentloaded" });
      assert.equal(response.status(), 200, route);
      const paint = loc => loc.first().evaluate(node => ({
        layers: getComputedStyle(node).backgroundImage,
        fill: getComputedStyle(node).webkitTextFillColor,
      }));
      for (const heading of [page.locator("main h1"), page.locator(subheading)]) {
        const { layers, fill } = await paint(heading);
        assert.match(layers, /linear-gradient/, route + ": heading has a gradient");
        assert.equal(fill, "rgba(0, 0, 0, 0)", route + ": gradient paints the letterforms");
      }
      const { layers } = await paint(page.locator(panel));
      assert.match(layers, /atlas-contours\.svg/, route + ": contour artwork");
      assert.match(layers, /linear-gradient/, route + ": gradient panel");
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
        route + ": no layout expansion at " + width);
    }
  }
  const finish = async (selector, label, art = /atlas-contours\.svg/, left = true) => {
    const node = page.locator(selector).first();
    await node.waitFor({state:"visible"});
    const css = await node.evaluate(el => {
      const style = getComputedStyle(el);
      return { image:style.backgroundImage, align:style.textAlign };
    });
    assert.match(css.image, art, label + ": contour");
    assert.match(css.image, /linear-gradient/, label + ": wash");
    if (left) assert.match(css.align, /^(start|left)$/, label + ": preserve left alignment");
  };
  for (const width of [320, 390, 1440]) {
    await page.setViewportSize({width,height:900});
    await visit("/index.html");
    for (const selector of [".discovery-form",".atlas-aside",".atlas-country-picks > a"])
      await finish(selector,"home " + width + " " + selector);
    for (const selector of [".community-links > a","#directoryBrowse > summary",".atlas-view-switch button"])
      await finish(selector,"home control " + width + " " + selector,/data:image\/svg/,!selector.endsWith("button"));
    await page.locator('[data-atlas-view="list"]').click();
    const countryList = page.locator(".country-directory");
    if (await countryList.getAttribute("open") === null) await countryList.locator(":scope > summary").click();
    await finish(".world-country-list > a","world country list " + width);
    await page.locator("#directoryBrowse > summary").click();
    await finish(".global-organization-row","global directory row " + width);

    for (const country of ["at","nl","us"]) {
      await visit("/countries/" + country + "/");
      for (const selector of ["#kereso","#countryEducationGrid > .card","#countryMapSummary"])
        await finish(selector,country + " " + width + " " + selector);
      assert.equal(await page.locator("#countryQuery").evaluate(el => getComputedStyle(el).backgroundImage),"none",
        country + " leaves text input clear");
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
        country + ": no layout expansion at " + width);
    }
    await visit("/countries/at/organizations/becsi-magyar-iskola.html");
    await finish("main > .section .membership","profile link tile " + width);
    await visit("/fejlesztesi-terv.html");
    await finish("main > .section","roadmap chapter " + width);
    await page.goto(base + "/bekuldes/?kind=new", {waitUntil:"domcontentloaded"});
    for (const selector of [".dor-submit-main",".dor-submit-sheet",".dor-mail-direct"])
      await finish(selector,"submission " + width + " " + selector);
    await finish(".dor-mode-nav a","submission choice " + width,/data:image\/svg/);
    assert.equal(await page.locator("#details").evaluate(el => getComputedStyle(el).backgroundImage),"none",
      "submission text field remains untextured");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
      "submission: no layout expansion at " + width);
  }
  await page.emulateMedia({ forcedColors: "active" });
  try {
    await page.goto(base + "/forrasok.html", { waitUntil: "domcontentloaded" });
    assert.notEqual(await page.locator("main h1").evaluate(node => getComputedStyle(node).webkitTextFillColor),
      "rgba(0, 0, 0, 0)", "high contrast mode keeps a solid readable title");
    await page.goto(base + "/bekuldes/", {waitUntil:"domcontentloaded"});
    for (const selector of [".dor-submit-main",".dor-submit-sheet",".dor-mode-nav a"]) {
      assert.equal(await page.locator(selector).first().evaluate(el => getComputedStyle(el).backgroundImage),"none",
        selector + ": forced colors omit decorative fills");
    }
  } finally {
    await page.emulateMedia({ forcedColors: "none" });
  }
  for (const width of [320, 390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const route of ["/index.html", "/countries/at/"]) {
      await visit(route);
      const brand = page.locator(".topbar .brand");
      assert.match(await brand.evaluate(node => getComputedStyle(node, "::before").backgroundImage),
        /dor-wordmark\.svg/, route + ": the approved wordmark is painted");
      assert.ok(await brand.evaluate(node => {
        const b = node.getBoundingClientRect();
        const guide = document.querySelector(".site-guide-toggle")?.getBoundingClientRect();
        const menu = document.querySelector(".menu-toggle")?.getBoundingClientRect();
        return b.right <= innerWidth && (!guide?.width || b.right <= guide.left) && (!menu?.width || b.right <= menu.left);
      }), route + ": wordmark does not intersect the navigation controls");
      assert.match(await page.locator('link[rel="icon"]').first().getAttribute("href"),
        /favicon\.svg\?v=dor-logo-clean-20261217/, route + ": versioned favicon");
      const footerLogo=page.locator("footer .footer-name img");
      assert.equal(await footerLogo.count(),1,route + ": the same logo appears in the footer");
      assert.match(await footerLogo.getAttribute("src"),/dor-wordmark\.svg\?v=clean-20261217/);
      const nav = page.locator("footer .footer-nav");
      const resources = nav.getByRole("group", { name: "A DÖR-ről", exact: true });
      const legal = nav.getByRole("group", { name: "Jogi információk", exact: true });
      assert.equal(await resources.count(), 1, route + ": grouped site information");
      assert.equal(await legal.getByRole("link", { name: "Impresszum", exact: true }).count(), 1);
      const settings = legal.getByRole("button", { name: "Adatvédelmi beállítások", exact: true });
      assert.equal(await settings.count(), 1, route + ": privacy button within legal links");
      const links = await nav.locator("a, button").evaluateAll(nodes => nodes.map(node => {
        const rect = node.getBoundingClientRect();
        const css = getComputedStyle(node);
        return { minTouch: rect.height, left: rect.left, right: rect.right,
          decoration: css.textDecorationLine, frame: getComputedStyle(node, "::before").content };
      }));
      for (const link of links) {
        assert.ok(link.minTouch >= 44 && link.left >= 0 && link.right <= width, route + ": footer control geometry " + width);
        assert.match(link.frame, /^(none|normal)$/, route + ": no partial boxes in the footer");
        assert.equal(link.decoration, "none", route + ": no default underlines in the footer");
      }
    }
  }
  const fallback = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  try {
    const noScript = await fallback.newPage();
    await noScript.goto(base + "/forrasok.html", { waitUntil: "domcontentloaded" });
    await noScript.getByRole("link", { name: "Fejlesztési terv: mi működik, és mi következik?" }).click();
    assert.equal(new URL(noScript.url()).pathname, "/fejlesztesi-terv.html",
      "roadmap is discoverable via methodology without JavaScript");
    assert.equal(await noScript.getByRole("heading", { name: "Fejlesztési terv", level: 1 }).isVisible(), true);
  } finally {
    await fallback.close();
  }
  console.log("Verified directory, country roles, reading chapters and roadmap navigation across mobile and desktop.");
} finally {
  await browser.close();
}

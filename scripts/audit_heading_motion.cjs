const assert = require("node:assert/strict");
const { chromium, devices } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const base = process.env.DORAPP_TEST_BASE || "http://127.0.0.1:4173";
const title = "#communityTitle";

(async () => {
  const browser = await chromium.launch({
    ...(process.env.DORAPP_CHROMIUM_EXECUTABLE ? { executablePath: process.env.DORAPP_CHROMIUM_EXECUTABLE } : {}),
    args: ["--no-sandbox"]
  });
  try {
    for (const settings of [
      { ...devices["iPhone 13"], viewport: { width: 390, height: 760 } },
      { viewport: { width: 1440, height: 850 } }
    ]) {
      const page = await browser.newPage({ ...settings, reducedMotion: "no-preference" });
      await page.addInitScript(() => {
        localStorage.setItem("dorapp_analytics_consent", "denied");
        window.headingStarts = [];
        const animate = HTMLElement.prototype.animate;
        HTMLElement.prototype.animate = function (...args) {
          if (this.dataset.headingMotion === "entering") window.headingStarts.push(this.id);
          return animate.apply(this, args);
        };
      });
      await page.goto(base, { waitUntil: "load" });
      assert.equal(await page.locator("#discoveryTitle").getAttribute("data-heading-motion"), null);
      const heading = page.locator(title);
      assert.equal(await heading.getAttribute("data-heading-motion"), null);
      assert.equal(await heading.evaluate(h => h.getBoundingClientRect().top > innerHeight), true);
      assert.equal(await heading.evaluate(h => getComputedStyle(h).opacity), "1");
      await heading.evaluate(h => h.scrollIntoView({ block: "center", behavior: "instant" }));
      await page.waitForFunction(sel => document.querySelector(sel)?.dataset.headingMotion === "entered", title);
      await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
      await heading.evaluate(h => h.scrollIntoView({ block: "center", behavior: "instant" }));
      assert.equal(await page.evaluate(() => window.headingStarts.filter(x => x === "communityTitle").length), 1);
      assert.match(await heading.innerText(), /Kapcsolódj a magyar közösségekhez/);
      await page.close();
    }

    for (const options of [{ reducedMotion: "reduce" }, { javaScriptEnabled: false }]) {
      const page = await browser.newPage({ ...options, viewport: { width: 390, height: 760 } });
      await page.goto(base, { waitUntil: "load" });
      const heading = page.locator(title);
      await heading.evaluate(h => h.scrollIntoView({ block: "center", behavior: "instant" }));
      assert.equal(await heading.getAttribute("data-heading-motion"), null);
      assert.match(await heading.innerText(), /Kapcsolódj a magyar közösségekhez/);
      await page.close();
    }
    console.log("Homepage heading motion: desktop, mobile, one-time entrance and readable fallbacks passed.");
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });

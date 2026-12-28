import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { chromium } from "playwright";

const base = new URL(process.env.DORAPP_TEST_BASE || "http://127.0.0.1:4173");
const artifact = process.env.DORAPP_WORLD_COVERAGE_OUTPUT || "artifacts/world-coverage-report.json";
const text = {
  reviewed:"Áttekintett ország",
  "verified-zero":"Dokumentáltan nincs igazolt találat",
  "in-progress":"Kutatás alatt",
  untouched:"Még nem kutatott"
};
const colors = {reviewed:"rgb(75, 130, 103)","verified-zero":"rgb(185, 122, 107)",
  "in-progress":"rgb(201, 181, 141)",untouched:"rgb(221, 220, 213)"};
const swatches = {reviewed:"ready","verified-zero":"zero","in-progress":"building",untouched:"unresearched"};
const expected = new Map([
  ["be","reviewed"], ["lr","untouched"], ["fr","verified-zero"], ["ma","in-progress"],
  ["py","in-progress"], ["se","in-progress"], ["uy","in-progress"],
  ["au","in-progress"], ["za","in-progress"], ["at","in-progress"], ["nl","in-progress"],
  ["dk","in-progress"], ["us","in-progress"], ["cn","in-progress"], ["li","in-progress"]
]);
const zero = (iso) => ({
  country:iso, status:"verified-zero", unresolvedStrongCandidates:[],
  coverage:["organizations","education","media","religious","scouting","cultural","events","historical"]
    .map(category=>({category,status:"reviewed-no-confirmed-findings"})),
  canonicalOrganizationIds:[],canonicalEducationIds:[],
  negativeEvidence:{
    checkedAt:"2026-12-01",nextReviewAt:"2027-01-01",
    sources:["https://source.example.invalid/one","https://source.example.invalid/two"],
    queryScope:"Synthetic scope",method:"Synthetic independent sources"
  }
});
const zeros = {organizations:0,activities:0,entities:0,events:0,education:0};
const b = await chromium.launch({
  executablePath:process.env.DORAPP_CHROMIUM_EXECUTABLE || undefined,
  args:["--no-sandbox"]
});
const results=[];
const check = async (width, name, test) => {
  try { await test(); results.push({width,name,status:"passed"}); }
  catch(e) { results.push({width,name,status:"failed",detail:e?.message || String(e)}); }
};
const showMap = async (page) => {
  const control=page.locator('[data-atlas-view="map"]');
  if(await control.getAttribute("aria-pressed")!=="true") await control.click();
  await page.waitForFunction(()=>document.querySelector("#atlasBrowse")?.dataset.atlasLayout==="map");
  if(await page.locator("#worldMapViewport").isVisible()) await page.locator("#worldMapViewport").scrollIntoViewIfNeeded();
};
const pageFor = async (width, mode) => {
  const page = await b.newPage({viewport:{width,height:960},deviceScaleFactor:1});
  page.setDefaultTimeout(7500);
  await page.route("**/*",async (route) => {
    const url = new URL(route.request().url());
    if(url.origin !== base.origin) return route.abort();
    if(mode === "svg-unavailable" && url.pathname === "/assets/world-map.svg") return route.fulfill({status:503,body:"Unavailable"});
    if(mode === "registry-unavailable" && url.pathname === "/data/global.json") return route.fulfill({status:503,body:"Unavailable"});
    if(mode !== "fixture") return route.continue();
    if(url.pathname === "/data/global.json"){
      const response = await route.fetch();
      const json = await response.json();
      const replace = {
        // Keep this synthetic untouched case independent of the daily research queue.
        // The separate normal run still validates the real registry/list/map agreement.
        lr:{researchStatus:"unresearched",counts:zeros,lastResearchAttemptAt:null,lastBroadVerifiedAt:null,discoveryCandidateCount:0},
        fr:{researchStatus:"verified-zero",counts:zeros},
        ma:{researchStatus:"verified-zero",counts:zeros},
        za:{researchStatus:"verified-zero",counts:{...zeros,education:1}},
        cn:{researchStatus:"unresearched",counts:zeros,lastResearchAttemptAt:"2026-12-01"}
      };
      for(const row of json.countries) Object.assign(row,replace[row.iso2] || {});
      return route.fulfill({response,json});
    }
    const match = url.pathname.match(/^\/data\/countries\/([a-z]{2})\/research-completion\.json$/);
    if(!match) return route.continue();
    const iso = match[1];
    if(iso === "fr" || iso === "ma" || iso === "za"){
      const evidence = zero(iso);
      if(iso === "ma") evidence.negativeEvidence.sources[1] = evidence.negativeEvidence.sources[0];
      return route.fulfill({json:evidence});
    }
    if(iso === "nl") return route.fulfill({status:503,body:"Unavailable"});
    if(iso === "dk" || iso === "us"){
      const response = await route.fetch();
      const json = await response.json();
      if(iso === "dk") json.coverage[0].status = "partial";
      if(iso === "us") json.regionalCoverage[0].status = "technical-failure";
      return route.fulfill({response,json});
    }
    return route.continue();
  });
  await page.goto(base.href,{waitUntil:"networkidle"});
  const initialMode="map";
  assert.equal(await page.locator("#atlasBrowse").getAttribute("data-atlas-layout"),initialMode);
  assert.equal(await page.locator('[data-atlas-view="'+initialMode+'"]').getAttribute("aria-pressed"),"true");
  assert.equal(await page.locator(".atlas-country-picks").isVisible(),true);
  if(mode!=="registry-unavailable") assert.equal(await page.locator("#worldMapViewport").isVisible(),true,"The default map is visible on mobile and desktop");
  await showMap(page);
  if(mode!=="svg-unavailable"&&mode!=="registry-unavailable"){
    await page.waitForFunction(()=>document.querySelector("#worldMap")?.contentDocument?.querySelector("[data-coverage-status]"));
  }
  return page;
};
const mapFrame = page => page.frame({name:"worldMap"});
const selectors = (page,iso) => [page.locator('#worldCountryList a[href="countries/'+iso+'/"]'), mapFrame(page).locator('#'+iso)];
const codeStatus = (page) => page.locator("#worldMapStatus").textContent();
const localRoute = (page,iso) => page.waitForURL(new URL("countries/"+iso+"/",base).href,{timeout:7500});

try {
  for(const width of [320,1440]){
    const p = await pageFor(width,"fixture");
    const pageErrors=[];
    p.on("pageerror",error=>pageErrors.push(error.message));
    await p.locator("#worldCoverageFilter:enabled").waitFor();
    await mapFrame(p).locator('[id="fr"][data-coverage-status]').waitFor();
    await p.locator(".atlas-legend-details > summary").click();
    await check(width,"Map legend remains available and explains the research states",async()=>{
      assert.equal(await p.locator(".world-legend").isVisible(),true);
      for(const label of Object.values(text)) assert.ok((await p.locator(".world-legend").textContent()).includes(label));
    });
    await check(width,"Native keyboard activates fallback button and focuses summary with full 249 entries",async()=>{
      await p.locator("[data-open-country-list]").focus();
      await p.keyboard.press("Enter");
      assert.equal(await p.locator(".country-directory summary").evaluate(e=>e===document.activeElement),true);
      assert.equal(await p.locator("#worldCountryList a").count(),249);
      assert.match(await p.locator("#worldCountryCount").textContent(),/249/);
    });
    await p.mouse.move(2,2);
    for(const [iso,status] of expected){
      await check(width,`classification and presentation: ${iso} / ${status}`,async()=>{
        const [row,shape] = selectors(p,iso);
        assert.equal(await row.getAttribute("data-coverage-status"),status);
        assert.ok((await row.textContent()).includes(text[status]));
        if(iso==="li"){
          assert.equal(await shape.count(),0);
          assert.equal(await row.isVisible(),true);
          return;
        }
        assert.equal(await shape.getAttribute("data-coverage-status"),status);
        assert.equal(await shape.getAttribute("aria-label"),await shape.locator(":scope > title").textContent());
        assert.ok((await shape.getAttribute("aria-label")).includes(text[status]));
        const featured = ["at","nl","us"].includes(iso);
        const mapColor = colors[status];
        assert.equal(await shape.getAttribute("data-map-featured"),featured ? "true" : null);
        assert.equal(await shape.getAttribute("data-map-showcase"),featured ? "true" : null);
        if(featured) assert.match(await shape.getAttribute("aria-label"),/Kutatás alatt.*Bemutatópélda/);
        // Browser style sampling can race a real fill transition; require the exact settled paint.
        await mapFrame(p).waitForFunction(({iso,color}) => {
          const country=document.getElementById(iso);
          const paint=country?.matches("g") ? country.querySelector("path,polygon") : country;
          return !!paint && getComputedStyle(paint).fill===color;
        }, {iso,color:mapColor}, {timeout:3000});
        assert.equal(await p.locator(".legend-"+swatches[status]).evaluate(e=>getComputedStyle(e).backgroundColor),colors[status]);
      });
    }
    await check(width,"Zero state is dated; published record and technical evidence failures do not imply zero",async()=>{
      assert.match(await selectors(p,"fr")[0].textContent(),/2026-12-01/);
      assert.match(await selectors(p,"za")[0].textContent(),/Kutatás alatt/);
      for(const iso of ["at","nl","us"]){
        const [row,shape] = selectors(p,iso);
        assert.match(await row.textContent(),/Kutatás alatt/);
        assert.match(await shape.getAttribute("aria-label"),/Kutatás alatt.*Bemutatópélda/);
        assert.equal(await shape.getAttribute("data-map-featured"),"true");
      }
    });
    await check(width,"Filter projects same state to all countries and interactive map; reset restores all",async()=>{
      const filter=p.locator("#worldCoverageFilter");
      for(const state of Object.keys(text)){
        await filter.selectOption(state);
        const matching=await p.locator("#worldCountryList a").evaluateAll(rows=>rows.map(row=>row.dataset.coverageStatus));
        assert.ok(matching.length);
        assert.ok(matching.every(value=>value===state));
        const active=await mapFrame(p).locator('[data-coverage-status][tabindex="0"]').evaluateAll(shapes=>shapes.map(shape=>shape.dataset.coverageStatus));
        assert.ok(active.length);
        assert.ok(active.every(value=>value===state));
        assert.equal(await mapFrame(p).locator('[data-coverage-status][tabindex="-1"]:not([aria-hidden="true"])').count(),0);
      }
      await filter.selectOption("");
      assert.equal(await p.locator("#worldCountryList a").count(),249);
      assert.equal(await mapFrame(p).locator('[data-coverage-status][tabindex="-1"]').count(),0);
    });
    await check(width,"Switching to the country list clears the hidden map-state filter",async()=>{
      const filter=p.locator("#worldCoverageFilter");
      await filter.selectOption("reviewed");
      const filtered=await p.locator("#worldCountryList a").evaluateAll(rows=>rows.map(row=>row.dataset.coverageStatus));
      assert.ok(filtered.length>0&&filtered.length<249);
      assert.ok(filtered.every(status=>status==="reviewed"));
      await p.locator('[data-atlas-view="list"]').click();
      assert.equal(await filter.inputValue(),"");
      assert.equal(await p.locator("#worldMapViewport").isVisible(),false);
      assert.equal(await p.locator("#worldCountryList").isVisible(),true);
      assert.equal(await p.locator("#worldCountryList a").count(),249);
      assert.equal(await p.locator('[data-atlas-view="list"]').getAttribute("aria-pressed"),"true");
      assert.equal(await mapFrame(p).locator('[data-coverage-status][tabindex="-1"]').count(),0);
    });
    await showMap(p);
    await check(width,"Map observes one focus label, shows visible outline, and Enter visits correct country",async()=>{
      const [,shape]=selectors(p,"be");
      await shape.focus();
      const label=await shape.getAttribute("aria-label");
      assert.equal(await codeStatus(p),label);
      assert.equal(await shape.evaluate(e=>e.style.outlineStyle),"solid");
      await Promise.all([localRoute(p,"be"),p.keyboard.press("Enter")]);
    });
    await check(width,"No page errors, page does not overflow",async()=>{
      await p.goto(base.href,{waitUntil:"domcontentloaded"});
      await showMap(p);
      await p.locator("#worldCoverageFilter:enabled").waitFor();
      assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth),true);
      assert.deepEqual(pageErrors,[]);
    });
    await p.close();

    const ordinary = await pageFor(width,"normal");
    await check(width,"Actual registry has 249 one-to-one country destinations and aligns all mapped states",async()=>{
      await ordinary.locator("[data-open-country-list]").click();
      await mapFrame(ordinary).waitForFunction(palette => {
        const shapes=[...document.querySelectorAll("[data-coverage-status]")];
        return shapes.length>150 && shapes.every(shape=>{
          const paint=shape.matches("g") ? shape.querySelector("path,polygon,rect,circle,ellipse") : shape;
          return !!paint && getComputedStyle(paint).fill===palette[shape.dataset.coverageStatus];
        });
      }, colors, {timeout:3000});
      const counts=await ordinary.evaluate(colors=>{
        const doc=document.querySelector("#worldMap").contentDocument;
        const registry=[...document.querySelectorAll("#worldCountryList a")];
        const byRoute=new Map(registry.map(a=>[a.getAttribute("href"),a]));
        const mapped=[...doc.querySelectorAll("[data-coverage-status]")];
        return {
          total:registry.length, unique:byRoute.size, mapped:mapped.length,
          mismatched:mapped.filter(shape=>byRoute.get("countries/"+shape.id.toLowerCase()+"/")?.dataset.coverageStatus!==shape.dataset.coverageStatus)
            .map(shape=>shape.id),
          colorMismatches:mapped.filter(shape=>{
            const paint=shape.matches("g") ? shape.querySelector("path,polygon,rect,circle,ellipse") : shape;
            return !paint || doc.defaultView.getComputedStyle(paint).fill!==colors[shape.dataset.coverageStatus];
          }).map(shape=>shape.id),
          status:Object.fromEntries(["reviewed","verified-zero","in-progress","untouched"].map(status=>[status,
            registry.filter(a=>a.dataset.coverageStatus===status).length]))
        };
      },colors);
      assert.equal(counts.total,249);
      assert.equal(counts.unique,249);
      assert.ok(counts.mapped>150);
      assert.deepEqual(counts.mismatched,[]);
      assert.deepEqual(counts.colorMismatches,[]);
      results.push({width,name:"Actual registry distribution",status:"info",detail:counts});
    });
    await check(width,"Showcase badges do not override the country research-state colors",async()=>{
      await ordinary.locator("#worldCoverageFilter:enabled").waitFor();
      const colorsAndStates = await ordinary.evaluate(() => {
        const doc = document.querySelector("#worldMap").contentDocument;
        return ["at","nl","us"].map(iso => {
          const country = doc.getElementById(iso);
          const paint = country.matches("g") ? country.querySelector("path,polygon") : country;
          return [country.dataset.coverageStatus,doc.defaultView.getComputedStyle(paint).fill];
        });
      });
      assert.deepEqual(colorsAndStates,["in-progress","reviewed","reviewed"].map(status => [status,colors[status]]));
      assert.equal(await ordinary.locator(".atlas-country-picks .atlas-demo-tag").count(),3);
      for(const iso of ["at","nl","us"]){
        const badge=mapFrame(ordinary).locator(`[data-showcase-badge="${iso}"]`);
        assert.equal(await badge.count(),1);
        assert.equal(await badge.locator("rect").getAttribute("fill"),"#37434A");
      }
      await ordinary.locator(".atlas-legend-details > summary").click();
      assert.match(await ordinary.locator(".world-legend-note").textContent(),/zöld szín kizárólag.*dokumentáltan áttekintettük és lezártuk.*nem kutatási státusz/);
    });
    await check(width,"Physical pointer click selects an actual visible SVG area",async()=>{
      await ordinary.locator("#worldCoverageFilter:enabled").waitFor();
      const reject=ordinary.locator(".consent-reject");
      if(await reject.isVisible()) await reject.click();
      await ordinary.locator("#worldMap").scrollIntoViewIfNeeded();
      const point=await ordinary.locator("#worldMap").evaluate(object=>{
        const doc=object.contentDocument;
        const el=doc.getElementById("br");
        const bounds=el.getBoundingClientRect();
        const outer=object.getBoundingClientRect();
        for(let x=bounds.left+2;x<bounds.right;x+=2) for(let y=bounds.top+2;y<bounds.bottom;y+=2){
          const hit=doc.elementFromPoint(x,y);
          const worldX=outer.left+x, worldY=outer.top+y;
          if(hit && (el===hit || el.contains(hit)) && document.elementFromPoint(worldX,worldY)===object)
            return {x:worldX,y:worldY};
        }
        throw new Error("No usable interior point for map shape");
      });
      await Promise.all([localRoute(ordinary,"br"),ordinary.mouse.click(point.x,point.y)]);
    });
    await ordinary.close();

    const unavailable=await pageFor(width,"svg-unavailable");
    await check(width,"SVG unavailable leaves 249 keyboard-accessible country links and a truthful status",async()=>{
      await unavailable.locator("#worldCoverageFilter:enabled").waitFor();
      await unavailable.waitForFunction(()=>document.querySelector("#worldMapCoverage")?.textContent?.includes("nem tölthető"));
      await unavailable.locator("[data-open-country-list]").focus();
      await unavailable.keyboard.press("Enter");
      assert.equal(await unavailable.locator("#worldCountryList a").count(),249);
      await unavailable.locator('#worldCountryList a[href="countries/li/"]').focus();
      await Promise.all([localRoute(unavailable,"li"),unavailable.keyboard.press("Enter")]);
    });
    await unavailable.close();

    const outage=await pageFor(width,"registry-unavailable");
    await check(width,"Registry unavailable is explicit; no inference of untouched countries",async()=>{
      await outage.locator("#worldMapStatus[role=alert]").waitFor();
      assert.equal(await outage.locator("#worldMapViewport").isVisible(),false);
      assert.equal(await outage.locator("#worldCoverageFilter").isDisabled(),true);
      assert.match(await outage.locator("#worldCountryList").textContent(),/átmenetileg nem érhető el/);
      assert.equal(await outage.locator("#worldCountryList a").count(),0);
    });
    await outage.close();
  }
  const compact = await pageFor(390,"normal");
  await check(390,"The atlas headline uses its available width and wraps at narrow or enlarged text sizes",async()=>{
    await compact.evaluate(() => document.fonts.ready);
    const measure = () => compact.locator("#atlasTitle").evaluate(el => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return {lines:range.getClientRects().length, fits:el.scrollWidth <= el.clientWidth,
        pageFits:document.documentElement.scrollWidth <= window.innerWidth};
    });
    for(const width of [320,360,375,390,430]){
      await compact.setViewportSize({width,height:960});
      const result = await measure();
      assert.ok(result.fits && result.pageFits,"No overflow at "+width+"px");
      if(width >= 360) assert.equal(result.lines,1,"Single line when it fits at "+width+"px");
    }
    await compact.setViewportSize({width:390,height:960});
    await compact.locator("#atlasTitle").evaluate(el => {el.style.fontSize="200%";});
    const result = await measure();
    assert.ok(result.lines > 1 && result.fits && result.pageFits,"Larger text must remain free to wrap");
  });
  await compact.close();
} finally {
  await b.close();
}
const failed=results.filter(item=>item.status==="failed");
const report={
  checks:results.length, failed:failed.length,results,
  scope:"Chromium at 320 and 1440; heading reflow at 320–430; fixture-only closed-zero cases are not live geographic claims.",
  notTested:["Physical mobile gestures or iOS Safari", "Actual assistive screen-reader announcements", "Whether every underlying external claim is true"]
};
await mkdir(dirname(artifact),{recursive:true});
await writeFile(artifact,JSON.stringify(report,null,2)+"\n");
console.log(JSON.stringify({checks:results.length, failed, report:artifact}));
if(failed.length) process.exitCode=1;

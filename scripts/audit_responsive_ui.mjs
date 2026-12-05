import { chromium } from "playwright";
import fs from "node:fs/promises";

const base=process.env.DORAPP_TEST_BASE||"http://127.0.0.1:4173";
const widths=[320,375,390,621,768,1024,1180,1280,1440,1600,1920,2560,3840];
// Event pages are regenerated from the active feed; never pin the UI audit to an expired event.
const eventPages=(await fs.readdir("esemenyek")).filter(name=>name.endsWith(".html")).sort();
const eventRoute=eventPages.length ? "/esemenyek/"+encodeURIComponent(eventPages[0]) : null;
const routes=[
  "/index.html",
  "/countries/at/",
  "/countries/es/",
  "/szervezetek/becsi-magyar-iskola.html",
  "/oktatas/abis-linz-hungarian.html",
  ...(eventRoute ? [eventRoute] : []),
  "/kategoriak/csalad.html",
  "/tartomanyok/wien.html",
  "/forrasok.html",
  "/adatminoseg.html",
  "/impresszum.html",
  "/countries/at/organizations/becsi-magyar-iskola.html",
  "/countries/at/education/abis-linz-hungarian.html"
];
const screenshotWidths=new Set([320,390,768,1440,2560,3840]);
const screenshotRoutes=new Set(["/index.html","/countries/at/","/countries/es/","/szervezetek/becsi-magyar-iskola.html","/forrasok.html","/adatminoseg.html"]);
const report={generatedAt:new Date().toISOString(),widths,routes,pages:[],interactions:{},failures:[]};
await fs.mkdir("artifacts/ui-screenshots",{recursive:true});

const browser=await chromium.launch({headless:true,
  ...(process.env.DORAPP_CHROMIUM_EXECUTABLE ? {executablePath:process.env.DORAPP_CHROMIUM_EXECUTABLE,args:["--no-sandbox"]} : {})
});
const context=await browser.newContext();
await context.addInitScript(()=>localStorage.setItem("dorapp_analytics_consent","denied"));
const revealHomeSection=async(page,id)=>{
  const panel=page.locator("#"+id);
  if(await panel.getAttribute("open")===null) await panel.locator(":scope > summary").click();
};
const searchFirstScreen=page=>page.evaluate(()=>{
  const q=document.querySelector("#discoveryQuery")?.getBoundingClientRect();
  const ids=["atlasBrowse","directoryBrowse","calendarBrowse"];
  return Boolean(q && q.top>=0 && q.bottom<innerHeight*0.7 &&
    document.querySelector("#discoveryResults")?.hidden &&
    ids.every(id=>!document.getElementById(id)?.open));
});

for(const width of widths){
  for(const route of routes){
    const page=await context.newPage();
    await page.setViewportSize({width,height:width<=621?844:1000});
    const response=await page.goto(base+route,{waitUntil:"networkidle",timeout:45000});
    await page.waitForTimeout(120);
    const audit=await page.evaluate(()=>{
      const root=document.documentElement;
      const visible=el=>{
        const style=getComputedStyle(el);
        const rect=el.getBoundingClientRect();
        return style.display!=="none"&&style.visibility!=="hidden"&&rect.width>0&&rect.height>0;
      };
      const clipped=[...document.querySelectorAll("button,summary,input,select,h1,h2,h3")]
        .filter(visible)
        .filter(el=>el.scrollWidth>el.clientWidth+2&&!["auto","scroll"].includes(getComputedStyle(el).overflowX))
        .slice(0,12)
        .map(el=>({tag:el.tagName,text:(el.textContent||el.getAttribute("aria-label")||"").trim().slice(0,80)}));
      return {
        title:document.title,
        designLoaded:[...document.styleSheets].some(sheet=>(sheet.href||"").includes("design-editorial.css")),
        horizontalOverflow:root.scrollWidth>innerWidth+2,
        scrollWidth:root.scrollWidth,
        innerWidth,
        clipped,
        hasHeader:!!document.querySelector(".topbar"),
        hasFooter:!!document.querySelector("footer"),
        hasMain:!!document.querySelector("main"),
        hero: (() => {
          if (!document.body.classList.contains("world-home")) return null;
          const image=document.querySelector(".discovery-art");
          const title=document.querySelector("#discoveryTitle");
          const search=document.querySelector("#discoveryQuery");
          if (!image || !title || !search) return {pass:false};
          const img=image.getBoundingClientRect();
          const heading=title.getBoundingClientRect();
          const field=search.getBoundingClientRect();
          const mobile=matchMedia("(max-width:640px)").matches;
          return {
            width:Math.round(img.width), height:Math.round(img.height),
            pass:image.complete&&image.naturalWidth===600&&image.getAttribute("alt")===""&&
              img.width>0&&img.height>0&&img.left>=0&&img.right<=innerWidth+1&&
              img.bottom<=field.top&&field.bottom<innerHeight*0.7&&
              (mobile ? heading.bottom<img.top && img.height<img.width/2 : heading.right<=img.left)
          };
        })()
      };
    });
    const row={width,route,status:response?.status()||0,...audit};
    report.pages.push(row);
    if(row.status>=400||!row.designLoaded||row.horizontalOverflow||row.clipped.length||!row.hasHeader||!row.hasFooter||!row.hasMain||(route==="/index.html"&&!row.hero?.pass))report.failures.push(row);
    if(screenshotWidths.has(width)&&screenshotRoutes.has(route)){
      const slug=route.replace(/^\/+|\/+$/g,"").replace(/[^a-z0-9]+/gi,"-")||"home";
      // Long documents at ultra-wide widths can exceed Chromium's bitmap limit.
      // Keep auditing the whole DOM, but cap the screenshot artifact's pixel area.
      const pageHeight=await page.evaluate(()=>document.documentElement.scrollHeight);
      const fullPage=pageHeight<=8192 && pageHeight*width<=12_000_000;
      await page.screenshot({path:`artifacts/ui-screenshots/${slug}-${width}.png`,fullPage});
      row.screenshotMode=fullPage?"whole-page":"viewport";
    }
    await page.close();
  }
}

const warmFullBleed=(page,id)=>page.locator("#"+id+" > section").evaluate(section=>{
  const style=getComputedStyle(section);
  const paint=getComputedStyle(section,"::before");
  const rect=section.getBoundingClientRect();
  return style.backgroundColor==="rgb(247, 243, 235)" &&
    paint.boxShadow.includes("rgb(247, 243, 235)") && paint.pointerEvents==="none" &&
    paint.clipPath.startsWith("inset(0px") && rect.left>0 && rect.right<innerWidth &&
    document.documentElement.scrollWidth<=innerWidth+2;
});

const desktopAtlas=await context.newPage();
await desktopAtlas.setViewportSize({width:1440,height:960});
await desktopAtlas.goto(base+"/index.html",{waitUntil:"networkidle"});
report.interactions.searchFirstDesktop=await searchFirstScreen(desktopAtlas);
await revealHomeSection(desktopAtlas,"atlasBrowse");
report.interactions.atlasWarmFullBleedDesktop=await warmFullBleed(desktopAtlas,"atlasBrowse");
const atlasDesktop=await desktopAtlas.evaluate(()=>{
  const map=document.querySelector(".world-map-shell").getBoundingClientRect();
  const list=document.querySelector(".country-directory").getBoundingClientRect();
  const search=document.querySelector("#globalSearch").getBoundingClientRect();
  const primary=document.querySelector("#discoveryQuery").getBoundingClientRect();
  return { mapTop:map.top, mapRight:map.right, mapWidth:map.width, listTop:list.top, listLeft:list.left, searchBottom:search.bottom, primaryBottom:primary.bottom };
});
report.interactions.atlasDesktopWayfinding=atlasDesktop.listLeft>atlasDesktop.mapRight&&Math.abs(atlasDesktop.listTop-atlasDesktop.mapTop)<30&&atlasDesktop.mapWidth>600&&atlasDesktop.primaryBottom<atlasDesktop.searchBottom&&atlasDesktop.searchBottom<atlasDesktop.mapTop;
console.log("Atlas desktop geometry",JSON.stringify(atlasDesktop));
await revealHomeSection(desktopAtlas,"directoryBrowse");
report.interactions.directoryWarmFullBleedDesktop=await warmFullBleed(desktopAtlas,"directoryBrowse");
await revealHomeSection(desktopAtlas,"calendarBrowse");
report.interactions.calendarWarmFullBleedDesktop=await warmFullBleed(desktopAtlas,"calendarBrowse");
await desktopAtlas.close();


const page=await context.newPage();
await page.setViewportSize({width:390,height:844});
let searchIndexRequests=0;
page.on("request",request=>{if(request.url().endsWith("/data/global-search-index.json")) searchIndexRequests++;});
await page.goto(base+"/index.html",{waitUntil:"networkidle"});
report.interactions.atlasDoesNotPrefetchDirectory=searchIndexRequests===0;
report.interactions.closedCountryListIsNotRendered=await page.locator("#worldCountryList a").count()===0;
report.interactions.searchFirstMobile=await searchFirstScreen(page);
await revealHomeSection(page,"atlasBrowse");
report.interactions.atlasWarmFullBleedMobile=await warmFullBleed(page,"atlasBrowse");
const atlas=await page.evaluate(()=>{
  const rect=selector=>document.querySelector(selector).getBoundingClientRect();
  const map=rect(".world-map-viewport"), search=rect("#globalSearch");
  const dir=rect(".country-directory"), primary=rect("#discoveryQuery");
  return primary.bottom<search.top&&search.bottom<map.top&&map.bottom<dir.top&&map.width>=280;
});
report.interactions.atlasMobileStacking=atlas;
await page.locator(".country-directory summary").focus();
await page.keyboard.press("Enter");
await page.waitForSelector("#worldCountryList a");
report.interactions.countryListDisclosure=await page.locator(".country-directory").getAttribute("open")!==null && (await page.locator("#worldCountryList a").count())===249;
await page.locator(".country-directory summary").click();
await page.locator("[data-open-country-list]").click();
report.interactions.worldMapFallbackList=await page.locator('#worldCountryList a[href="countries/li/"]').isVisible();
await page.locator(".country-directory summary").click();
await page.locator("#globalSearch").focus();
await page.locator("#globalSearch").fill("Ausztria");
await page.waitForSelector("#globalSearchSuggestions button");
report.interactions.searchIndexFetchedOnDemand=searchIndexRequests===1;
report.interactions.searchSuggestions=await page.locator("#globalSearchSuggestions button").count()>0;
await page.locator("#globalSearch").press("ArrowDown");
const activeOption=page.locator("#globalSearchSuggestions button.active");
report.interactions.searchKeyboardActive=await activeOption.count()===1
  && await page.locator("#globalSearch").getAttribute("aria-activedescendant")===await activeOption.getAttribute("id");
await page.locator("#globalSearch").press("Escape");
report.interactions.searchEscape=await page.locator("#globalSearchSuggestions").getAttribute("hidden")!==null
  && await page.locator("#globalSearch").getAttribute("aria-activedescendant")===null;
await revealHomeSection(page,"directoryBrowse");
report.interactions.directoryWarmFullBleedMobile=await warmFullBleed(page,"directoryBrowse");
await page.locator("#organizationSearch").fill("___nincs_ilyen_szervezet___");
await page.waitForTimeout(150);
report.interactions.directoryEmpty=await page.locator("#organizationEmpty").isVisible();
await page.locator("#organizationReset").click();
report.interactions.directoryReset=(await page.locator("#organizationSearch").inputValue())==="";
const beforeZoom=await page.locator("#worldMapZoomValue").textContent();
await page.locator("#worldMapZoomIn").click();
report.interactions.worldMapZoom=beforeZoom!==await page.locator("#worldMapZoomValue").textContent();
const toggle=page.locator(".menu-toggle");
report.interactions.mobileMenuPresent=await toggle.count()===1;
if(await toggle.count()){
  await toggle.click();
  const opened=await toggle.getAttribute("aria-expanded")==="true";
  await page.keyboard.press("Escape");
  report.interactions.mobileMenu=opened&&await toggle.getAttribute("aria-expanded")==="false";
}
await revealHomeSection(page,"calendarBrowse");
report.interactions.calendarWarmFullBleedMobile=await warmFullBleed(page,"calendarBrowse");
await page.close();

const deepLink=await context.newPage();
await deepLink.setViewportSize({width:390,height:844});
await deepLink.goto(base+"/index.html?q=Ausztria",{waitUntil:"networkidle"});
await deepLink.locator("#discoveryResults").waitFor();
report.interactions.homeSearchDeepLink=(await deepLink.locator("#discoveryQuery").inputValue())==="Ausztria";
await revealHomeSection(deepLink,"atlasBrowse");
await deepLink.waitForSelector("#globalSearchSuggestions button");
report.interactions.atlasSearchDeepLink=(await deepLink.locator("#globalSearch").inputValue())==="Ausztria";
await deepLink.close();

const country=await context.newPage();
await country.setViewportSize({width:390,height:844});
await country.goto(base+"/countries/at/",{waitUntil:"networkidle"});
await country.waitForFunction(()=>{
  const map=document.querySelector("#countrySubdivisionMap");
  return map?.contentDocument?.documentElement?.dataset?.dorappCountryMapBound==="true";
},{timeout:15000});
await country.locator("[data-country-map-zoom-in]").click();
await country.waitForFunction(()=>document.querySelector(".country-map-viewport")?.classList.contains("is-zoomed"));
report.interactions.countryMapZoom=await country.locator(".country-map-viewport").evaluate(element=>element.classList.contains("is-zoomed"));
await country.close();

const spain=await context.newPage();
await spain.setViewportSize({width:390,height:844});
await spain.goto(base+"/countries/es/",{waitUntil:"networkidle"});
await spain.waitForFunction(()=>document.querySelectorAll("#countryRegion option").length>=20);
await spain.locator("#countryRegion").selectOption("madrid");
await spain.waitForFunction(()=>document.querySelectorAll("#countryOrgGrid article").length>=2&&document.querySelectorAll("#countryEducationGrid article").length>=1);
report.interactions.spainRegionFilter=await spain.locator("#countryOrgGrid article").count()>=2&&await spain.locator("#countryEducationGrid article").count()>=1;
await spain.locator("#countryReset").click();
await spain.locator("#countryQuery").fill("KultKapocs");
await spain.waitForSelector('#countryDirectoryResults a[href="organizations/kultkapocs.html"]');
report.interactions.spainOrganizationSearch=await spain.locator('#countryDirectoryResults a[href="organizations/kultkapocs.html"]').count()===1;
await spain.close();

const cityLink=await context.newPage();
await cityLink.goto(base+"/countries/at/?city=graz",{waitUntil:"networkidle"});
report.interactions.countryCityDeepLink=await cityLink.locator("#countryCity").inputValue()==="Graz" &&
  await cityLink.locator("#countryOrgGrid article").count()>0 &&
  (await cityLink.locator("#countryOrgGrid article").allTextContents()).every(t=>t.includes("Graz"));
await cityLink.goto(base+"/countries/at/?q=Bécsi%20Magyar%20Iskola",{waitUntil:"networkidle"});
report.interactions.countryQueryDeepLink=await cityLink.locator("#countryQuery").inputValue()==="Bécsi Magyar Iskola" &&
  (await cityLink.locator("#countryOrgGrid").textContent()).includes("Bécsi Magyar Iskola");
await cityLink.locator("#countryReset").click();
report.interactions.countryDeepLinkReset=!new URL(cityLink.url()).searchParams.has("q") && await cityLink.locator("#countryQuery").inputValue()==="";
await cityLink.close();

// The same eligible event set must feed the full calendar and its compact
// preview: neither expired records nor a nonmatching address may take slots.
const matchingEventPage=await context.newPage();
await matchingEventPage.setViewportSize({width:320,height:844});
await matchingEventPage.clock.setFixedTime(new Date("2030-01-02T12:00:00Z"));
const fixtureEvent=(id,name,startDate,address)=>({id,name,startDate,address,city:"Wien",region:"wien"});
const matchingEventsFixture=[
  ...Array.from({length:9},(_,i)=>fixtureEvent("expired-"+i,"Lejárt próba "+i,"2030-01-01","Atlas próbatér")),
  fixtureEvent("further-out","Későbbi próba","2030-01-04T17:00:00+01:00","Másik próbatér"),
  fixtureEvent("matching-address","Korábbi próba","2030-01-03T17:00:00+01:00","Atlas próbatér")
];
await matchingEventPage.route("**/data/countries/at/events.json",route=>route.fulfill({json:{events:matchingEventsFixture}}));
await matchingEventPage.goto(base+"/countries/at/",{waitUntil:"networkidle"});
const previewEvents=matchingEventPage.locator('#countryDirectoryResults a[href^="events/"]');
const upcomingGrid=matchingEventPage.locator('#countryEventGrid article');
report.interactions.countryUpcomingPreviewBeforeLimit=await previewEvents.count()===2 && await upcomingGrid.count()===2
  && await previewEvents.first().getAttribute("href")==="events/matching-address.html";
report.interactions.countryPreviewDateMatchesCalendar=await previewEvents.count()===2
  && (await previewEvents.first().locator(".directory-card-date").textContent())==="Időpont: "+await upcomingGrid.first().locator(".date").textContent();
await matchingEventPage.locator("#countryAddress").fill("Atlas próbatér");
report.interactions.countryPreviewAndCalendarSameAddress=await previewEvents.count()===1 && await upcomingGrid.count()===1
  && await previewEvents.first().getAttribute("href")==="events/matching-address.html";
await matchingEventPage.locator("#countryAddress").fill("___nem_letezo_helyszin___");
report.interactions.countryAddressNoUnrelatedPreview=await previewEvents.count()===0 && await upcomingGrid.count()===0
  && await matchingEventPage.locator("#countryDirectoryCount").textContent()==="0 közvetlen találat az aktuális szűrésben";
await matchingEventPage.close();

const noData=await context.newPage();
let ignoredRequests=0;
noData.on("request",r=>{if(/data\/countries\/li\/(organizations|education)\.json/.test(r.url())) ignoredRequests++});
await noData.goto(base+"/countries/li/",{waitUntil:"networkidle"});
report.interactions.expectedMissingDatasetIsNotAnOutage=ignoredRequests===0 &&
  await noData.getByText(/még nincs közzétett adat/).isVisible() &&
  await noData.locator("p.country-status-banner[role=alert]").count()===0;
await noData.route("**/data/countries/at/organizations.json",r=>r.fulfill({status:404}));
await noData.goto(base+"/countries/at/",{waitUntil:"networkidle"});
report.interactions.expectedCountryDataset404IsAnOutage=(await noData.locator("p.country-status-banner[role=alert]").textContent()).includes("organizations.json");
await noData.close();

// Verify that transient API failures are not represented as genuine empty results.
const failurePage=await context.newPage();
await failurePage.route("**/data/global-search-index.json",route=>route.abort());
await failurePage.goto(base+"/index.html",{waitUntil:"networkidle"});
await revealHomeSection(failurePage,"directoryBrowse");
await failurePage.locator("#organizationSearch").fill("próba");
await failurePage.waitForFunction(()=>document.querySelector("#organizationCount")?.textContent?.includes("nem tölthetők be"));
report.interactions.directoryFetchErrorVisible=await failurePage.locator("#organizationCount").textContent().then(x=>x.includes("Próbáld újra"));
await failurePage.unroute("**/data/global-search-index.json");
await failurePage.locator("#organizationSearch").fill("Ausztria");
await failurePage.waitForFunction(()=>!document.querySelector("#organizationCount")?.textContent?.includes("nem tölthetők be"));
report.interactions.directoryFetchRetry=!(await failurePage.locator("#organizationCount").textContent()).includes("nem tölthetők be");
await failurePage.route("**/data/global-events.json",route=>route.abort());
await revealHomeSection(failurePage,"calendarBrowse");
await failurePage.locator("#globalCalendarSearch").fill("próba");
await failurePage.waitForFunction(()=>document.querySelector("#globalCalendarCount")?.textContent?.includes("nem tölthető be"));
report.interactions.calendarFetchErrorVisible=(await failurePage.locator("#globalCalendarCount").textContent()).includes("Próbáld újra");
await failurePage.unroute("**/data/global-events.json");
await failurePage.locator("#globalCalendarSearch").fill("");
await failurePage.waitForFunction(()=>!document.querySelector("#globalCalendarCount")?.textContent?.includes("nem tölthető be"));
report.interactions.calendarFetchRetry=!(await failurePage.locator("#globalCalendarCount").textContent()).includes("nem tölthető be");
await failurePage.close();

// A registry outage must be communicated instead of leaving a silently blank map.
const registryFailure=await context.newPage();
await registryFailure.route("**/data/global.json",route=>route.abort());
await registryFailure.goto(base+"/index.html",{waitUntil:"networkidle"});
await revealHomeSection(registryFailure,"atlasBrowse");
await registryFailure.waitForFunction(()=>document.querySelector("#worldMapStatus")?.textContent?.includes("átmenetileg nem érhetők el"));
report.interactions.registryFetchErrorVisible=(await registryFailure.locator("#worldMapStatus").textContent()).includes("Frissítsd az oldalt");
await registryFailure.close();

const consentContext=await browser.newContext();
const consentPage=await consentContext.newPage();
const analyticsRequests=[];
await consentPage.route(/googletagmanager\.com|google-analytics\.com/,route=>route.fulfill({
  status:200,contentType:"application/javascript",body:"/* analytics intercepted by CI */"
}));
consentPage.on("request",request=>{if(request.url().includes("googletagmanager.com"))analyticsRequests.push(request.url())});
await consentPage.goto(base+"/index.html",{waitUntil:"networkidle"});
report.interactions.analyticsBeforeConsent=analyticsRequests.length;
await consentPage.locator(".consent-accept").click();
await consentPage.waitForTimeout(500);
report.interactions.analyticsAfterConsentRequest=analyticsRequests.length>0;
const storedConsent=()=>consentPage.evaluate(()=>localStorage.getItem("dorapp_analytics_consent"));
const disabled=()=>consentPage.evaluate(()=>window["ga-disable-G-1FC22JEX2F"]===true);
await consentPage.locator(".consent-settings").click();
report.interactions.openSettingsKeepsConsent=(await storedConsent())==="granted" && !(await disabled());
await consentPage.locator(".consent-reject").click();
report.interactions.analyticsDisabledOnWithdrawal=(await storedConsent())==="denied" && (await disabled());
const countBeforeReload=analyticsRequests.length;
await consentPage.reload({waitUntil:"networkidle"});
report.interactions.noNewAnalyticsAfterWithdrawal=analyticsRequests.length===countBeforeReload && (await disabled());
await consentContext.close();

const legalContext=await browser.newContext();
await legalContext.addInitScript(()=>localStorage.setItem("dorapp_analytics_consent","granted"));
const legalPage=await legalContext.newPage();
let searchAnalyticsRequests=0;
await legalPage.route("**/gtag/js?**",route=>{searchAnalyticsRequests++;return route.abort();});
await legalPage.goto(base+"/?q=marai", {waitUntil:"networkidle"});
report.interactions.atlasSearchTermsNotSent=searchAnalyticsRequests===0;
const legalLink=legalPage.locator("footer").getByRole("link",{name:"Impresszum",exact:true});
report.interactions.legalFooterLink=(await legalLink.count())===1;
await legalPage.goto(base+"/impresszum.html", {waitUntil:"domcontentloaded"});
report.interactions.legalAttribution=await legalPage.locator("#keszito").getByText("Be Smart Kids Club",{exact:true}).isVisible()
  && await legalPage.locator("#fenntarto").getByText("Ausztriai Magyar Egyesületek és Szervezetek Központi Szövetsége",{exact:true}).isVisible();
report.interactions.legalPrivacyContact=(await legalPage.locator("#adatvedelem a[href='mailto:iroda@kozpontiszovetseg.at']").count())===1;
await legalContext.close();

const wiki = await context.newPage();
await wiki.setViewportSize({width:390,height:844});
await wiki.goto(base + "/wikipedia/", {waitUntil:"domcontentloaded"});
await wiki.locator("#wikiQuery").fill("marai sandor");
report.interactions.wikiAccentInsensitive = await wiki.locator(".wiki-results li:visible").count() === 1
  && await wiki.locator("#marai-sandor:visible").count() === 1;
await wiki.locator("#wikiKind").selectOption("living");
report.interactions.wikiStatusFilters = await wiki.locator("#wikiEmpty").isVisible();
await wiki.locator("#wikiQuery").clear();
await wiki.locator("#wikiCountry").selectOption("at");
report.interactions.wikiCountryPerson = await wiki.locator("#banhalmi-norbert:visible .wiki-badge").isVisible();
await wiki.locator("#wikiKind").selectOption("organization");
report.interactions.wikiOrganizations = await wiki.locator("#at-becsi-magyar-iskola:visible .wiki-badge").isVisible();
report.interactions.wikiNoOverflow = await wiki.evaluate(()=>document.documentElement.scrollWidth <= innerWidth);
await wiki.goto(base + "/countries/at/organizations/becsi-magyar-iskola.html", {waitUntil:"domcontentloaded"});
report.interactions.wikiOrganizationProfile = await wiki.locator('.hero .wiki-badge[href*="B%C3%A9csi_Magyar_Iskola"]').count() === 1
  && await wiki.locator('.source-list .wiki-badge[href*="B%C3%A1nhalmi_Norbert"]').count() === 1;
await wiki.goto(base + "/index.html", {waitUntil:"domcontentloaded"});
await revealHomeSection(wiki,"atlasBrowse");
await wiki.locator("#globalSearch").fill("marai sandor");
await wiki.locator("#globalSearchSuggestions").getByRole("option", {name:/Márai Sándor/}).waitFor();
await wiki.locator("#globalSearch").press("ArrowDown");
await wiki.locator("#globalSearch").press("Enter");
await wiki.waitForURL("**/wikipedia/#marai-sandor");
report.interactions.wikiMainSearch = await wiki.locator("#marai-sandor .wiki-badge").isVisible();
await wiki.close();

for(const [key,value] of Object.entries(report.interactions)){
  if(key==="analyticsBeforeConsent"?value!==0:value!==true)report.failures.push({interaction:key,value});
}
await fs.writeFile("artifacts/responsive-ui-report.json",JSON.stringify(report,null,2));
await browser.close();
if(report.failures.length){
  console.error(JSON.stringify(report.failures.slice(0,30),null,2));
  process.exit(1);
}
console.log(`responsive_ui pages=${report.pages.length} screenshots=${screenshotWidths.size*screenshotRoutes.size} interactions=${Object.keys(report.interactions).length}`);

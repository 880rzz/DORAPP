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
  if(id==="atlasBrowse"){
    const mapButton=page.locator('[data-atlas-view="map"]');
    if(await mapButton.getAttribute("aria-pressed")!=="true") await mapButton.click();
    await page.waitForFunction(()=>document.querySelector("#atlasBrowse")?.dataset.atlasLayout==="map");
    return;
  }
  const panel=page.locator("#"+id);
  if(await panel.getAttribute("open")===null) await panel.locator(":scope > summary").click();
};
const openCountryDirectory=async(page)=>{
  const directory=page.locator(".country-directory");
  if(await directory.getAttribute("open")===null) await directory.locator(":scope > summary").click();
  await page.waitForSelector("#worldCountryList a");
};
const searchFirstScreen=page=>page.evaluate(()=>{
  const q=document.querySelector("#discoveryQuery")?.getBoundingClientRect();
  const ids=["directoryBrowse","calendarBrowse"];
  const mode="map";
  return Boolean(q && q.top>=0 && q.bottom<innerHeight*0.7 &&
    document.querySelector("#discoveryResults")?.hidden &&
    ids.every(id=>!document.getElementById(id)?.open) &&
    document.querySelector("#atlasBrowse")?.tagName==="SECTION" &&
    document.querySelector("#atlasBrowse")?.dataset.atlasLayout===mode &&
    document.querySelector('[data-atlas-view="'+mode+'"]')?.getAttribute("aria-pressed")==="true" &&
    !document.querySelector(".country-directory")?.open &&
    document.querySelectorAll(".atlas-country-picks a").length===5);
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
        atlasTheme:getComputedStyle(root).getPropertyValue("--accent").trim().toLowerCase()==="#183f35",
        editorialRulesIntact:[...document.styleSheets].some(sheet=>{
          if(!(sheet.href||"").includes("design-editorial.css")) return false;
          const rules=[...sheet.cssRules];
          return [".whatsapp-fab", ".world-legend .legend-ready", ".atlas-panel"].every(selector=>
            rules.some(rule=>rule.selectorText===selector));
        }),
        homeLayout:(()=>{
          if(!document.body.classList.contains("world-home")) return null;
          const mobile=matchMedia("(max-width:760px)").matches;
          const mode="map";
          const map=document.querySelector("#worldMapViewport");
          const visibleMap=!!map&&visible(map);
          // The desktop filter wrapper uses display:contents, so measure its usable controls.
          const visibleFilters=["#discoveryCountry","#discoveryCity","#discoveryCategory"]
            .every(selector=>{const field=document.querySelector(selector);return !!field&&visible(field);});
          return document.querySelector("#atlasBrowse")?.dataset.atlasLayout===mode &&
            document.querySelector('[data-atlas-view="'+mode+'"]')?.getAttribute("aria-pressed")==="true" &&
            document.querySelector('[data-atlas-view="list"]')?.getAttribute("aria-pressed")==="false" &&
            visibleMap && visibleFilters===!mobile &&
            document.querySelectorAll(".atlas-country-picks a").length===5;
        })()
      };
    });
    const homeTypography=route==="/index.html" ? await page.evaluate(()=>{
      const heading=document.getElementById("discoveryTitle");
      const range=document.createRange();
      range.selectNodeContents(heading);
      const lines=new Set([...range.getClientRects()].filter(r=>r.width>0).map(r=>Math.round(r.top))).size;
      const link=document.querySelector('.community-band p a[href*="programvalaszto"]');
      const linkStyle=getComputedStyle(link), arrow=getComputedStyle(link,"::after");
      const color=linkStyle.color, fontStyle=linkStyle.fontStyle, decoration=linkStyle.textDecorationLine;
      const arrowWidth=parseFloat(arrow.width)||0;
      const arrowMask=arrow.maskImage||arrow.webkitMaskImage;
      const internal=document.querySelector('.discovery-other a[href="wikipedia/"]');
      const frame=getComputedStyle(internal,"::before");
      const internalLinkReadable=getComputedStyle(internal).textDecorationLine==="none"&&
        frame.borderTopWidth==="0px"&&parseFloat(frame.borderBottomWidth)>0&&
        parseFloat(frame.borderBottomLeftRadius)>0&&parseFloat(frame.borderBottomRightRadius)>0&&
        getComputedStyle(internal,"::after").content==="none";
      const compact=matchMedia("(max-width:760px)").matches;
      const heroAsset=compact?"diaspora-hero-atlas-mobile.webp":"diaspora-hero-atlas.webp";
      const masthead=document.querySelector(".discovery-masthead");
      const heroPreloads=[...document.querySelectorAll('link[rel="preload"][as="image"]')].filter(link=>!link.media||matchMedia(link.media).matches);
      const heroPaint=compact ? getComputedStyle(document.querySelector(".discovery-hero"),"::before") : getComputedStyle(masthead);
      const heroReady=Boolean(masthead&&heroPaint.backgroundImage.includes("/"+heroAsset)&&
        heroPreloads.length===1&&new URL(heroPreloads[0].href).pathname.endsWith("/"+heroAsset));
      const search=document.getElementById("discoveryQuery");
      const searchBox=search.getBoundingClientRect();
      const opening=document.querySelector(".discovery-opening-logo");
      const searchHit=document.elementFromPoint(searchBox.x+searchBox.width/2,searchBox.y+searchBox.height/2);
      const openingUsable=!compact||(!search.disabled&&searchBox.bottom<=innerHeight&&searchHit===search&&
        heroPaint.pointerEvents==="none"&&getComputedStyle(opening).display!=="none");
      const actionPaint=getComputedStyle(document.querySelector(".discovery-submit")).backgroundImage;
      const buttonFinished=actionPaint.includes("linear-gradient")&&actionPaint.includes("image/svg+xml");
      return {lines,color,fontStyle,decoration,arrowWidth,arrowMask,internalLinkReadable,heroReady,openingUsable,buttonFinished,
        linkReadable:color==="rgb(245, 242, 234)" && fontStyle==="italic" && decoration==="none" &&
          arrowWidth>0 && arrowMask.includes("image/svg+xml") && !link.textContent.includes("↗") &&
          !link.querySelector("svg") && internalLinkReadable};
    }) : null;
    const row={width,route,status:response?.status()||0,...audit,homeTypography};
    if(homeTypography&&(!homeTypography.linkReadable||!homeTypography.heroReady||!homeTypography.openingUsable||!homeTypography.buttonFinished||(width>=1024&&homeTypography.lines!==1)))
      report.failures.push({width,route,homeTypography});
    report.pages.push(row);
    if(row.status>=400||!row.designLoaded||!row.atlasTheme||!row.editorialRulesIntact||row.horizontalOverflow||row.clipped.length||!row.hasHeader||!row.hasFooter||!row.hasMain||(route==="/index.html"&&!row.homeLayout))report.failures.push(row);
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

const desktopAtlas=await context.newPage();
await desktopAtlas.setViewportSize({width:1440,height:960});
await desktopAtlas.goto(base+"/index.html",{waitUntil:"networkidle"});
report.interactions.searchFirstDesktop=await searchFirstScreen(desktopAtlas);
await revealHomeSection(desktopAtlas,"atlasBrowse");
const atlasDesktop=await desktopAtlas.evaluate(()=>{
  const map=document.querySelector(".world-map-shell").getBoundingClientRect();
  const list=document.querySelector(".atlas-aside").getBoundingClientRect();
  const primary=document.querySelector("#discoveryQuery").getBoundingClientRect();
  return { mapTop:map.top, mapRight:map.right, mapWidth:map.width, listTop:list.top, listLeft:list.left, primaryBottom:primary.bottom };
});
report.interactions.atlasDesktopWayfinding=atlasDesktop.listLeft>atlasDesktop.mapRight&&Math.abs(atlasDesktop.listTop-atlasDesktop.mapTop)<30&&atlasDesktop.mapWidth>600&&atlasDesktop.primaryBottom<atlasDesktop.mapTop;
console.log("Atlas desktop geometry",JSON.stringify(atlasDesktop));
await desktopAtlas.locator('[data-atlas-view="list"]').click();
report.interactions.atlasDesktopListView=!(await desktopAtlas.locator("#worldMapViewport").isVisible()) &&
  await desktopAtlas.locator(".atlas-country-picks").isVisible() &&
  await desktopAtlas.locator('[data-atlas-view="list"]').getAttribute("aria-pressed")==="true";
await revealHomeSection(desktopAtlas,"atlasBrowse");
report.interactions.atlasDesktopMapRestored=await desktopAtlas.locator("#worldMapViewport").isVisible();
await desktopAtlas.close();


const page=await context.newPage();
await page.setViewportSize({width:390,height:844});
let searchIndexRequests=0;
let mapRequests=0;
page.on("request",request=>{if(request.url().endsWith("/data/global-search-index.json")) searchIndexRequests++;});
page.on("request",request=>{if(new URL(request.url()).pathname==="/assets/world-map.svg") mapRequests++;});
await page.goto(base+"/index.html",{waitUntil:"networkidle"});
report.interactions.atlasDoesNotPrefetchDirectory=searchIndexRequests===0;
report.interactions.mobileMapDefault=await page.locator("#worldMapViewport").isVisible() && await page.locator('[data-atlas-view="map"]').getAttribute("aria-pressed")==="true";
report.interactions.closedCountryListIsNotRendered=await page.locator("#worldCountryList a").count()===0;
report.interactions.searchFirstMobile=await searchFirstScreen(page);
await page.locator("#discoveryFiltersToggle").click();
report.interactions.mobileFiltersOpen=await page.locator("#discoveryFilters").isVisible() &&
  await page.locator("#discoveryFiltersToggle").getAttribute("aria-expanded")==="true";
await page.locator("#discoveryFiltersToggle").click();
report.interactions.mobileFiltersClose=!(await page.locator("#discoveryFilters").isVisible()) &&
  await page.locator("#discoveryFiltersToggle").getAttribute("aria-expanded")==="false";
await revealHomeSection(page,"atlasBrowse");
await page.locator("#worldMapViewport").scrollIntoViewIfNeeded();
await page.waitForFunction(()=>document.querySelector("#worldMap")?.contentDocument?.querySelector("[data-coverage-status]"));
report.interactions.mobileMapLoadedOnDemand=mapRequests===1;
const atlas=await page.evaluate(()=>{
  const rect=selector=>document.querySelector(selector).getBoundingClientRect();
  const map=rect(".world-map-viewport");
  const dir=rect(".atlas-aside"), primary=rect("#discoveryQuery");
  return primary.bottom<map.top&&map.bottom<dir.top&&map.width>=280;
});
report.interactions.atlasMobileStacking=atlas;
await page.locator('[data-atlas-view="list"]').click();
report.interactions.mobileListRestored=!(await page.locator("#worldMapViewport").isVisible()) &&
  await page.locator(".atlas-country-picks").isVisible() &&
  await page.locator('[data-atlas-view="list"]').getAttribute("aria-pressed")==="true";
await revealHomeSection(page,"atlasBrowse");
report.interactions.mobileMapReusesAsset=mapRequests===1;
await page.locator(".country-directory summary").focus();
await page.keyboard.press("Enter");
await page.waitForSelector("#worldCountryList a");
report.interactions.countryListDisclosure=await page.locator(".country-directory").getAttribute("open")!==null && (await page.locator("#worldCountryList a").count())===249;
await page.locator(".country-directory summary").click();
await page.locator("[data-open-country-list]").click();
report.interactions.worldMapFallbackList=await page.locator('#worldCountryList a[href="countries/li/"]').isVisible();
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
await page.close();

const deepLink=await context.newPage();
await deepLink.setViewportSize({width:390,height:844});
await deepLink.goto(base+"/index.html?q=Ausztria",{waitUntil:"networkidle"});
await deepLink.locator("#discoveryResults").waitFor();
report.interactions.homeSearchDeepLink=(await deepLink.locator("#discoveryQuery").inputValue())==="Ausztria";
await openCountryDirectory(deepLink);
await deepLink.waitForSelector("#globalSearchSuggestions button");
report.interactions.atlasSearchDeepLink=(await deepLink.locator("#globalSearch").inputValue())==="Ausztria";
await deepLink.goto(base+"/index.html?country=at&city=Wien",{waitUntil:"networkidle"});
report.interactions.mobileFilterDeepLinkVisible=await deepLink.locator("#discoveryFilters").isVisible() &&
  await deepLink.locator("#discoveryCountry").inputValue()==="at" &&
  await deepLink.locator("#discoveryCity").inputValue()==="Wien";
await deepLink.waitForFunction(()=>document.querySelectorAll('#discoveryCategory option[value^="org:"]').length>0);
const categoryValue=await deepLink.locator("#discoveryCategory").evaluate(select=>[...select.options].find(option=>option.value.startsWith("org:")).value);
await deepLink.goto(base+"/index.html?category="+encodeURIComponent(categoryValue),{waitUntil:"networkidle"});
await deepLink.waitForFunction(value=>document.querySelector("#discoveryCategory")?.value===value,categoryValue);
await deepLink.waitForSelector("#discoveryOrganizationsList li a");
report.interactions.categoryOnlyDeepLinkRestored=await deepLink.locator("#discoveryCategory").isVisible() &&
  await deepLink.locator("#discoveryFiltersToggle").getAttribute("aria-expanded")==="true" &&
  await deepLink.locator("#discoveryCountry").inputValue()==="" &&
  await deepLink.locator("#discoveryCity").inputValue()==="" &&
  await deepLink.locator("#discoveryQuery").inputValue()==="" &&
  !(await deepLink.locator("#discoveryEvents").isVisible());
await deepLink.goto(base+"/index.html",{waitUntil:"networkidle"});
await deepLink.locator('[data-discovery-query="iskola"]').click();
await deepLink.locator("#discoveryResults").waitFor();
await deepLink.waitForSelector("#discoveryOrganizationsList li a");
report.interactions.quickTopicRunsSearch=await deepLink.locator("#discoveryQuery").inputValue()==="iskola" &&
  await deepLink.locator("#discoveryOrganizationsList li a").count()>0;
await deepLink.close();

const country=await context.newPage();
await country.setViewportSize({width:390,height:844});
await country.goto(base+"/countries/at/",{waitUntil:"networkidle"});
await country.waitForFunction(()=>{
  const map=document.querySelector("#countrySubdivisionMap");
  return map?.contentDocument?.documentElement?.dataset?.dorappCountryMapBound==="true";
},{timeout:15000});
report.interactions.austriaMapFirst = await country.locator("main > .country-hero + #terkep").count()===1
  && await country.locator("#terkep + #kereso").count()===1;
report.interactions.austriaMapSageAndNineRegions=await country.locator("#terkep .country-region-button").count()===9
  && await country.locator("#countrySubdivisionMap").evaluate(map=>{
    const doc=map.contentDocument;
    const wien=doc.querySelector('[data-region="Wien"][role="button"]');
    return doc.querySelectorAll('[data-region][role="button"]').length===9
      && doc.defaultView.getComputedStyle(wien).fill==="rgb(168, 192, 170)";
  });
const mapShortcut=country.locator('.country-hero a[href="#terkep"]');
const listShortcut=country.locator('.country-hero a[href="#kozossegek"]');
report.interactions.austriaMapAndDirectoryShortcuts=await mapShortcut.isVisible() && await listShortcut.isVisible() &&
  (await mapShortcut.textContent()).includes("Ausztria térképe") &&
  (await listShortcut.textContent()).includes("A–Z");
const organizationNames=await country.locator("#countryOrgGrid article h3").allTextContents();
const huDirectoryOrder=new Intl.Collator("hu",{sensitivity:"base"});
report.interactions.austriaDirectoryHungarianOrder=organizationNames.length>0 &&
  organizationNames.every((name,i)=>i===0||huDirectoryOrder.compare(organizationNames[i-1],name)<=0);
const noScriptCountry=await browser.newContext({javaScriptEnabled:false});
const noScriptPage=await noScriptCountry.newPage();
await noScriptPage.goto(base+"/countries/at/",{waitUntil:"domcontentloaded"});
const staticOrganizationNames=await noScriptPage.locator("#countryOrgGrid article h3").allTextContents();
report.interactions.austriaStaticDirectoryHungarianOrder=staticOrganizationNames.length===organizationNames.length &&
  staticOrganizationNames.every((name,i)=>i===0||huDirectoryOrder.compare(staticOrganizationNames[i-1],name)<=0);
// Off-screen optimization must preserve the entire server-rendered directory,
// scroll-to-card geometry, visible content and keyboard-link access.
const lastStaticCard=noScriptPage.locator("#countryOrgGrid article").last();
await lastStaticCard.scrollIntoViewIfNeeded();
const staticLink=lastStaticCard.locator("a").first();
await staticLink.focus();
report.interactions.austriaDeferredStaticCard=await lastStaticCard.locator("h3").isVisible() &&
  await staticLink.isVisible() && await staticLink.evaluate(link=>{
    const r=link.getBoundingClientRect();
    return document.activeElement===link && r.height>0 && r.width>0 && r.bottom>0 && r.top<innerHeight &&
      link.closest("article").getBoundingClientRect().height>0;
  });
const lastLiveCard=country.locator("#countryOrgGrid article").last();
await lastLiveCard.scrollIntoViewIfNeeded();
const liveLink=lastLiveCard.locator("a").first();
await liveLink.focus();
report.interactions.austriaDeferredHydratedCard=await lastLiveCard.locator("h3").isVisible() &&
  await liveLink.isVisible() && await liveLink.evaluate(link=>{
    const r=link.getBoundingClientRect();
    return document.activeElement===link && r.height>0 && r.width>0 && r.bottom>0 && r.top<innerHeight &&
      link.closest("article").getBoundingClientRect().height>0;
  });
await country.locator(".country-hero").scrollIntoViewIfNeeded();
await noScriptCountry.close();
await country.locator("#countrySubdivisionMap").evaluate(map=>{
  const doc=map.contentDocument;
  const wien=doc.querySelector('[data-region="Wien"][role="button"]');
  wien.focus();
  wien.dispatchEvent(new doc.defaultView.KeyboardEvent("keydown",{key:"Enter",bubbles:true,cancelable:true}));
});
report.interactions.austriaMapRegionKeyboard=await country.locator("#countryRegion").inputValue()==="wien"
  && (await country.locator("#countryMapSummary").textContent()).includes("Bécs");
await country.locator("#countryAllRegions").click();
await country.locator("[data-country-map-zoom-in]").click();
await country.waitForFunction(()=>document.querySelector(".country-map-viewport")?.classList.contains("is-zoomed"));
report.interactions.countryMapZoom=await country.locator(".country-map-viewport").evaluate(element=>element.classList.contains("is-zoomed"));
await country.close();
const dutch=await context.newPage();
await dutch.setViewportSize({width:390,height:844});
await dutch.goto(base+"/countries/nl/",{waitUntil:"domcontentloaded"});
await dutch.waitForFunction(()=>document.querySelector("svg#countrySubdivisionMap")?.dataset.dorappCountryMapBound==="true");
report.interactions.netherlandsMapFitsMainland=await dutch.locator("svg#countrySubdivisionMap").evaluate(map=>{
  const mainland=[...map.querySelectorAll("path[data-region]")].filter(p=>!["Bonaire","Saba","Sint Eustatius"].includes(p.dataset.region));
  const rects=mainland.map(p=>p.getBoundingClientRect());
  return mainland.length===12 && map.querySelectorAll("path[role=button]").length===15 &&
    Math.max(...rects.map(r=>r.right))-Math.min(...rects.map(r=>r.left)) > map.getBoundingClientRect().width*.35;
});
await dutch.locator('svg#countrySubdivisionMap [data-region="Noord-Holland"]').evaluate(el=>{
  el.focus();
  el.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true,cancelable:true}));
});
report.interactions.netherlandsMapRegionKeyboard=await dutch.locator("#countryRegion").inputValue()==="Noord-Holland";
await dutch.locator("[data-country-map-zoom-in]").click();
report.interactions.netherlandsMapZoomIsScoped=await dutch.locator("[data-country-map-status]").textContent()==="150%" &&
  await dutch.evaluate(()=>window.visualViewport?.scale===1);
await dutch.close();

const unitedStates=await context.newPage();
await unitedStates.setViewportSize({width:390,height:844});
await unitedStates.goto(base+"/countries/us/",{waitUntil:"domcontentloaded"});
await unitedStates.waitForFunction(()=>document.querySelector("svg#countrySubdivisionMap")?.dataset.dorappCountryMapBound==="true"
  && document.querySelectorAll("#countryRegion option").length>=51);
report.interactions.unitedStatesScopeAndContrast = await unitedStates.locator("#terkep .country-region-button").count()===51
  && await unitedStates.locator('[data-region="Alaska"].country-region-button').evaluate(button=>getComputedStyle(button).opacity==="1")
  && await unitedStates.locator(".event-card-main[aria-label]").count()===0;
report.interactions.unitedStatesRegionalAtlas = await unitedStates.locator("main > .country-hero + #terkep + #kereso").count()===1
  && await unitedStates.locator("#forrasok a[href='https://hacusa.org/member-organizations/']").count()===1
  && await unitedStates.locator("svg#countrySubdivisionMap").evaluate(map=>{
    const mainland=[...map.querySelectorAll("path[data-region]")].filter(p=>!["Alaska","Hawaii"].includes(p.dataset.region));
    const boxes=mainland.map(p=>p.getBoundingClientRect());
    return map.querySelectorAll("path[role=button]").length===51 && mainland.length===49
      && Math.max(...boxes.map(b=>b.right))-Math.min(...boxes.map(b=>b.left))>map.getBoundingClientRect().width*.75;
  });
await unitedStates.locator('svg#countrySubdivisionMap [data-region="New York"]').dispatchEvent("keydown",{key:"Enter"});
report.interactions.unitedStatesMapKeyboard=await unitedStates.locator("#countryRegion").inputValue()==="New York";
await unitedStates.locator('svg#countrySubdivisionMap [data-region="Alaska"]').dispatchEvent("keydown",{key:"Enter"});
report.interactions.unitedStatesEmptyStateSelectable=await unitedStates.locator("#countryRegion").inputValue()==="Alaska";
await unitedStates.locator("[data-country-map-zoom-in]").click();
report.interactions.unitedStatesMapZoomIsScoped=await unitedStates.locator("[data-country-map-status]").textContent()==="150%"
  && await unitedStates.evaluate(()=>window.visualViewport?.scale===1);
await unitedStates.close();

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
report.interactions.expectedCountryDataset404IsAnOutage=
  (await noData.locator("p.country-status-banner[role=alert]").textContent()).includes("A szűrők most nem tölthetők be")
  && await noData.locator("#countryOrgGrid article").count()>100
  && await noData.locator("#countryRegion").isDisabled();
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
await legalPage.goto(base+"/?city=test", {waitUntil:"networkidle"});
report.interactions.noAnalyticsOnParameterizedEntry=searchAnalyticsRequests===0;
await legalPage.goto(base+"/bekuldes/", {waitUntil:"networkidle"});
report.interactions.noAnalyticsOnSubmission=searchAnalyticsRequests===0;
await legalPage.goto(base+"/?q=marai", {waitUntil:"networkidle"});
const legalLink=legalPage.locator("footer").getByRole("link",{name:"Impresszum",exact:true});
report.interactions.legalFooterLink=(await legalLink.count())===1;
await legalPage.goto(base+"/impresszum.html", {waitUntil:"domcontentloaded"});
report.interactions.legalAttribution=await legalPage.locator("#keszito").getByText("Be Smart Kids Club",{exact:true}).isVisible()
  && await legalPage.locator("#fenntarto").getByText("Ungarischer Kunst und Kultur Verein • Wien",{exact:true}).isVisible();
report.interactions.legalPrivacyContact=(await legalPage.locator("#adatvedelem a[href='mailto:dor@ukkv.at']").count())===1;
report.interactions.legalDisclosure=await legalPage.locator("#kozzetetel").isVisible()
  && (await legalPage.locator("#adatkezelok").innerText()).includes("Bánhalmi Norbert és Hierholcz Anna")
  && !(await legalPage.locator("#impresszum").innerText()).includes("079797621");
const legalFooterChecks=[];
for(const route of ["/", "/countries/at/", "/countries/at/organizations/becsi-magyar-iskola.html", "/wikipedia/", "/forrasok.html"]){
  for(const width of [320,1440]){
    await legalPage.setViewportSize({width,height:900});
    await legalPage.goto(base+route,{waitUntil:"domcontentloaded"});
    const footer=legalPage.locator("footer");
    const link=footer.getByRole("link",{name:"Impresszum",exact:true});
    const privacy=footer.getByRole("link",{name:"Adatvédelem",exact:true});
    const entry=(await link.count())===1 && await link.isVisible()
      && (await link.getAttribute("href"))==="/impresszum.html";
    const privacyEntry=(await privacy.count())===1 && await privacy.isVisible()
      && (await privacy.getAttribute("href"))==="/impresszum.html#adatvedelem";
    const fits=await footer.evaluate(node=>node.scrollWidth<=node.clientWidth+1);
    let disclosures=false;
    let contacts=false;
    if(entry){
      await link.click();
      await legalPage.waitForURL(new URL("/impresszum.html",base).href);
      const imprint=legalPage.locator("main #impresszum");
      const copy=await imprint.innerText();
      disclosures=!copy.includes("079797621") && copy.includes("Schwedenplatz 2 / Laurenzenberg 5, Top 8–9, 1010 Wien")
        && await imprint.locator("#fenntarto").isVisible()
        && await imprint.locator("#keszito").isVisible()
        && await imprint.locator("#kozzetetel").isVisible();
      contacts=true;
      for(const path of ["https://www.ukkv.at/","tel:+436503312090",
        "mailto:office@magyariskola.at","mailto:dor@ukkv.at"]){
        const contact=imprint.locator('a[href="'+path+'"]');
        contacts &&= (await contact.count())===1 && await contact.isVisible();
      }
    }
    legalFooterChecks.push({route,width,entry,privacyEntry,fits,disclosures,contacts});
  }
}
report.legalFooterChecks=legalFooterChecks;
report.interactions.legalFooterContactsAcrossTemplates=legalFooterChecks.every(check=>
  check.entry && check.privacyEntry && check.fits && check.disclosures && check.contacts);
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
await openCountryDirectory(wiki);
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

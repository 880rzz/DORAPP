import { chromium } from "playwright";
import fs from "node:fs/promises";
import path from "node:path";

// All controlled data below belongs to this QA harness. No real contact
// details or visitor-entered search terms are loaded into its report.
const base = new URL(process.env.DORAPP_TEST_BASE || "http://127.0.0.1:4173").origin;
const now = new Date("2030-01-02T12:00:00Z");
const widths = [320, 1440];
const knobs = ["Region","City","Organization","Activity","Program","Contact","Address","Query"];
const countryControls = knobs.map(k => "country"+k);
const report = {
  schemaVersion: 1, generatedAt: new Date().toISOString(), widths,
  scope: "Bounded, offline-fixture browser checks. These do not verify external facts or all query strings.",
  suites: [], strictFailures: [], findings: [],
  untested: [
    "Physical touch devices, Safari, Firefox, assistive-technology announcements, high-contrast and zoom environments.",
    "All possible query strings, all real-data semantic matches, and every country/category combination.",
    "Third-party destinations, source truth, actual search ranking intent and any information not in the local fixture.",
    "Country deep-link keys beyond city and q, and wiki/global-calendar URL persistence: no such controls are currently advertised.",
    "Map pan/pinch gestures; this audit covers the world registry list, search and filter connections."
  ]
};

const route = {
  at: "/countries/at/",
  primary: "/countries/at/organizations/becsi-magyar-iskola.html",
  alternate: "/countries/at/organizations/amaped.html",
  cityB: "/countries/at/organizations/amaped-baden.html",
  countryB: "/countries/es/organizations/kultkapocs.html",
  educationA: "/countries/at/education/abis-linz-hungarian.html",
  educationB: "/countries/at/education/amaped-klosterneuburg-education.html",
  eventA: "/countries/at/events/kicsi-svung-narnia-nyomaban-2026-12-06.html",
  eventB: "/countries/at/events/kicsi-svung-narnia-nyomaban-2026-12-07.html",
  eventC: "/countries/at/events/cserkesz-80-k%C3%B6rzeti-p%C3%BCnk%C3%B6sdi-t%C3%A1bor-2027-05-15.html",
  eventD: "/countries/de/events/hannoveri-mindenki-karacsonya-2026-12-13.html"
};

const orgs = [
 {id:"becsi-magyar-iskola",name:"Diófa Műhely",city:"Wien",region:"wien",activities:["Kézműves"],contactName:"Atlas Próba",email:"atlas-q@example.invalid",address:"Kőris tér"},
 {id:"amaped",name:"Boróka Központ",city:"Wien",region:"wien",activities:["Sport"],contactName:"Béta Próba",address:"Másik tér"},
 {id:"amaped-baden",name:"Diófa Műhely Baden",city:"Baden",region:"niederoesterreich",activities:["Kézműves"],contactName:"Gamma Próba",address:"Kőris tér"}
];
const education = [
 {id: "abis-linz-hungarian", name: "Diófa Műhely iskola", parentOrganizationId: orgs[0].id, city: "Wien", region: "wien", address: "Kőris tér"},
 {id: "amaped-klosterneuburg-education", name: "Boróka iskola", parentOrganizationId: orgs[1].id, city: "Baden", region: "niederoesterreich", address: "Másik tér"}
];
const event = (id,name,startDate,org,address) => ({
 id, name, startDate, organizerId: org.id, organizer: org.name, city: org.city,
 region: org.region, address, description: name
});
const countryEvents = [
 event("fixture-archive","Már lejárt", "2030-01-01",orgs[0],"Kőris tér"),
 event("kicsi-svung-narnia-nyomaban-2026-12-07","Boróka kupa","2030-01-04T10:00:00+01:00",orgs[1],"Másik tér"),
 event("kicsi-svung-narnia-nyomaban-2026-12-06","Diófa Műhely program","2030-01-03T11:00:00+01:00",orgs[0],"Kőris tér"),
 event("cserkesz-80-körzeti-pünkösdi-tábor-2027-05-15","Diófa Műhely Baden program","2030-01-05",orgs[2],"Kőris tér")
];
const orgRecord = (org, country, href, category) => ({
  ...org, label: org.name, type:"organization", country, countryLabel: country==="at"?"Ausztria":"Spanyolország",
  href, category, search: fold([org.name, org.city, ...org.activities].join(" "))
});
const indexItems = [
 {type:"country",label:"Ausztria",ready:true,href:route.at,search:"ausztria osterreich"},
 {type:"city",label:"Wien",countryLabel:"Ausztria",href:route.at+"?city=wien",search:"wien becs ausztria"},
 {type:"activity",label:"Kézműves",countryLabel:"Ausztria",href:route.at+"?q=k%C3%A9zm%C5%B1ves",search:"kezmuves ausztria"},
 ...orgs.map((o,i) => orgRecord(o,"at",[route.primary,route.alternate,route.cityB][i],i===1?"Sport":"Kultúra")),
 orgRecord({id:"kultkapocs",name:"Diófa Madrid",city:"Madrid",activities:["Kézműves"]},"es",route.countryB,"Kultúra"),
 ...Array.from({length:26},(_,i) => orgRecord({id:"page-"+i,name:"Lapozható próba "+String(i).padStart(2,"0"),city:"Wien",activities:["Mintasor"]},"at",route.primary,"Mintatípus")),
 {type:"organization",subtype:"education",id:"abis-linz-hungarian",label:"Diófa Iskola",country:"at",countryLabel:"Ausztria",href:route.educationA,search:"diofa iskola linz"},
 {type:"program",id:countryEvents[2].id,label:"Diófa Műhely program",href:route.eventA,search:"diofa muhely program",startDate:countryEvents[2].startDate},
 {type:"program",id:"fixture-archive",label:"Már lejárt",href:route.eventB,search:"mar lejart",startDate:"2030-01-01"}
];
const globalEvents = [
 { ...countryEvents[0], country:"at",countryLabel:"Ausztria",href:route.eventB },
 { ...countryEvents[2], country:"at",countryLabel:"Ausztria",venue:"Kőris terem",href:route.eventA,categories:["Kézműves"] },
 { ...countryEvents[1], country:"at",countryLabel:"Ausztria",venue:"Másik tér",href:route.eventB,categories:["Sport"] },
 { ...countryEvents[3], country:"de",countryLabel:"Németország",city:"Hannover",venue:"Kőris terem",href:route.eventD,categories:["Kézműves"] }
];
const fixtures = new Map([
 ["/data/global-search-index.json",{items:indexItems}],
 ["/data/global-events.json",{events:globalEvents}],
 ["/data/countries/at/organizations.json",{states:[{id:"wien",name:"Bécs"},{id:"niederoesterreich",name:"Alsó-Ausztria"}],organizations:orgs}],
 ["/data/countries/at/education.json",{institutions:education}],
 ["/data/countries/at/events.json",{events:countryEvents}]
]);
function fold(s) { return s.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().trim(); }
const sorted = a => [...a].sort();
const count = t => /^\s*(\d+)\b/.test(t || "") ? Number(RegExp.$1) : null;
const equal = (a,b) => JSON.stringify(a)===JSON.stringify(b);

const browser = await chromium.launch({
  headless: true,
  ...(process.env.DORAPP_CHROMIUM_EXECUTABLE ? {executablePath:process.env.DORAPP_CHROMIUM_EXECUTABLE,args:["--no-sandbox"]} : {})
});

async function open(context, path, overrides) {
  const page = await context.newPage();
  if (overrides) {
    for (const [pattern,handler] of overrides) await page.route(pattern,handler);
  }
  await page.clock.setFixedTime(now);
  await page.goto(base+path,{waitUntil:"domcontentloaded",timeout:12000});
  return page;
}

function record(suite,id,actual,expected=true) {
  const pass = equal(actual,expected);
  suite.cases.push({id,pass,...(!pass?{actual,expected}:{})});
  if (!pass) report.strictFailures.push({suite:suite.name,width:suite.width,id,actual,expected});
}
function finding(suite,id,expected,actual,meaning) {
  if(equal(expected,actual)) return;
  report.findings.push({suite:suite.name,width:suite.width,id,expected,actual,meaning});
}
async function waitText(page, sel, substring) {
  await page.waitForFunction(([s,t])=>document.querySelector(s)?.textContent.includes(t),[sel,substring],{timeout:8000});
}
async function inventory(page,suite,expectedIds,scopeSelector) {
  const rows = await page.locator(scopeSelector).evaluate((root)=>[...root.querySelectorAll("input,select")].map(el=>({
    id:el.id, tag:el.tagName.toLowerCase(), type:el.getAttribute("type") || "",
    labelled:Boolean(el.labels?.length || el.getAttribute("aria-label") || el.getAttribute("aria-labelledby"))
  })));
  suite.fields = rows;
  record(suite,"field-inventory",sorted(rows.map(x=>x.id)),sorted(expectedIds));
  record(suite,"all-controls-labelled",rows.every(x=>x.labelled));
}

function visiblePaths(root, selector) {
 return root.locator(selector).evaluateAll(els=>els.map(el=>new URL(el.href).pathname));
}

async function targets(page, suite, paths) {
  const unique=[...new Set(paths)];
  const sameOrigin = unique.every(p=>p.startsWith("/") && !p.startsWith("//"));
  record(suite,"target-local-origins",sameOrigin);
  if (!sameOrigin || unique.length > 20) {
    record(suite,"bounded-target-requests",false);
    return;
  }
  for(const [index,url] of unique.entries()) {
    const response=await page.request.get(base+url,{timeout:10000});
    record(suite,"target-http-"+index,[url,response.status()],[url,200]);
  }
}

const revealHomeSection=async(page,id)=>{
 if(id==="atlasBrowse"){
  // The atlas is a permanent section; its advanced search lives in the country disclosure.
  const directory=page.locator(".country-directory");
  if(await directory.getAttribute("open")===null) await directory.locator(":scope > summary").click();
  await page.locator("#globalSearch").waitFor();
  return;
 }
 const panel=page.locator("#"+id);
 if(await panel.getAttribute("open")===null) await panel.locator(":scope > summary").click();
};

async function discovery(context,suite) {
 const requests=[];
 const track=req=>requests.push(new URL(req.url()).pathname);
 context.on("request",track);
 const page=await open(context,"/");
 const q=page.locator("#discoveryQuery"), city=page.locator("#discoveryCity");
 const country=page.locator("#discoveryCountry"), category=page.locator("#discoveryCategory");
 const organization=page.locator("#discoveryOrganizations"), events=page.locator("#discoveryEvents");
 const orgPaths=()=>visiblePaths(page,"#discoveryOrganizationsList li a");
 const eventPaths=()=>visiblePaths(page,"#discoveryEventsList li a");
 await inventory(page,suite,["discoveryQuery","discoveryCountry","discoveryCity","discoveryCategory"],"#discoveryForm");
 record(suite,"idle-no-result-cards",await page.locator("#discoveryResults").isVisible(),false);
 record(suite,"idle-no-legacy-lists",await page.locator("#directoryBrowse[open],#calendarBrowse[open]").count(),0);
 record(suite,"idle-no-database-fetch",requests.filter(p=>["/data/global-search-index.json","/data/global-events.json"].includes(p)),[]);
 const filtersToggle=page.locator("#discoveryFiltersToggle");
 if(await filtersToggle.isVisible() && await filtersToggle.getAttribute("aria-expanded")!=="true") await filtersToggle.click();
 await country.focus();
 await page.waitForFunction(()=>document.querySelector("#discoveryCountry")?.options.length===250);
 record(suite,"country-options-do-not-load-result-feeds",requests.filter(p=>["/data/global-search-index.json","/data/global-events.json"].includes(p)),[]);
 await city.fill("Bécs");
 await waitText(page,"#discoveryEventCount","2 találat");
 record(suite,"city-alias-keeps-only-vienna-events",await eventPaths(),[route.eventA,route.eventB]);
 await country.selectOption("at");
 await category.selectOption("org:kultura");
 await waitText(page,"#discoveryOrganizationCount","1 találat");
 record(suite,"city-country-and-organization-category",await orgPaths(),[route.primary]);
 record(suite,"organization-category-hides-event-lane",await events.isVisible(),false);
 await category.selectOption("event:kezmuves");
 await waitText(page,"#discoveryEventCount","1 találat");
 record(suite,"city-country-and-event-category",await eventPaths(),[route.eventA]);
 record(suite,"event-category-hides-organization-lane",await organization.isVisible(),false);
 await category.selectOption("");
 await q.fill("koris ter"); await q.press("Enter");
 await waitText(page,"#discoveryStatus","1 szervezeti vagy oktatási adatlap");
 record(suite,"address-signal-organization-exact-route",await orgPaths(),[route.primary]);
 record(suite,"address-signal-event-exact-route",await eventPaths(),[route.eventA]);
 await q.fill("mar lejart"); await q.press("Enter");
 await waitText(page,"#discoveryEventCount","0 találat");
 record(suite,"past-events-not-exposed",await eventPaths(),[]);
 await page.locator("#discoveryClear").click();
 record(suite,"clear-all-filters",[await q.inputValue(),await city.inputValue(),await country.inputValue(),await category.inputValue()],["","","",""]);
 record(suite,"clear-returns-idle",await page.locator("#discoveryResults").isVisible(),false);
 record(suite,"clear-restores-keyboard-focus",await q.evaluate(el=>document.activeElement===el));
 await page.goto(base+"/?city=B%C3%A9cs&country=at",{waitUntil:"domcontentloaded"});
 await waitText(page,"#discoveryEventCount","2 találat");
 record(suite,"city-country-deep-link",[await city.inputValue(),await country.inputValue()],["Bécs","at"]);
 record(suite,"city-country-deep-link-targets",await eventPaths(),[route.eventA,route.eventB]);
 record(suite,"result-layout-no-overflow",await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await targets(page,suite,await eventPaths());
 await page.goto(base+"/",{waitUntil:"domcontentloaded"});
 await q.fill("Diofa Iskola");
 await page.getByRole("button",{name:"Oktatás",exact:true}).click();
 await waitText(page,"#discoveryEducationCount","1 találat");
 record(suite,"main-search-education-and-accent-free-query",await visiblePaths(page,"#discoveryEducationList li a"),[route.educationA]);
 record(suite,"main-search-education-only",await events.isVisible() || await organization.isVisible(),false);
 const educationLink=new URL(await page.locator("#discoveryShare").getAttribute("href"),base);
 record(suite,"main-search-no-typing-in-active-url",[new URL(page.url()).search,educationLink.searchParams.get("q"),educationLink.searchParams.get("type")],["","Diofa Iskola","education"]);
 await page.goto(educationLink.href,{waitUntil:"domcontentloaded"});
 await waitText(page,"#discoveryEducationCount","1 találat");
 record(suite,"main-search-share-restores-kind",await page.getByRole("button",{name:"Oktatás",exact:true}).getAttribute("aria-pressed"),"true");
 await q.fill("teljesen-ismeretlen-123");
 await waitText(page,"#discoveryStatus","még gyűjtjük az információt");
 record(suite,"main-search-zero-explains-coverage",await visiblePaths(page,"#discoveryEducationList li a"),[]);
 await page.getByRole("button",{name:"Programok",exact:true}).click();
 await q.fill("");
 await page.locator("#discoveryWhen").selectOption("7");
 await waitText(page,"#discoveryEventCount","3 találat");
 const dateLink=new URL(await page.locator("#discoveryShare").getAttribute("href"),base);
 record(suite,"main-search-filter-only-share-uses-privacy-marker",[dateLink.searchParams.has("q"),dateLink.searchParams.get("type"),dateLink.searchParams.get("days")],[true,"event","7"]);
 await page.goto(dateLink.href,{waitUntil:"domcontentloaded"});
 await waitText(page,"#discoveryEventCount","3 találat");
 record(suite,"main-search-period-deep-link",await page.locator("#discoveryWhen").inputValue(),"7");
 await page.goto(base+"/?q=Diofa+Iskola&type=education&category=event%3Akezmuves&days=7",{waitUntil:"domcontentloaded"});
 await waitText(page,"#discoveryEducationCount","1 találat");
 const normalized=new URL(await page.locator("#discoveryShare").getAttribute("href"),base);
 record(suite,"conflicting-bookmarked-kind-wins",[await category.inputValue(),await page.locator("#discoveryWhen").inputValue(),normalized.searchParams.get("category"),normalized.searchParams.get("days")],["","",null,null]);
 record(suite,"main-search-actions-fit-mobile",await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.close();
 context.off("request",track);

 const degraded=await open(context,"/",[["**/data/global-events.json",r=>r.fulfill({status:503,body:"test unavailable"})]]);
 await degraded.locator("#discoveryQuery").fill("Diófa Műhely");
 await degraded.locator("#discoveryQuery").press("Enter");
 await waitText(degraded,"#discoveryStatus","átmenetileg nem elérhető");
 record(suite,"calendar-failure-keeps-organization-data",await visiblePaths(degraded,"#discoveryOrganizationsList li a"),[route.primary,route.cityB]);
 record(suite,"calendar-failure-not-reported-as-zero",await degraded.locator("#discoveryEventCount").textContent(),"");
 await degraded.unroute("**/data/global-events.json");
 await degraded.locator("#discoveryQuery").press("Enter");
 await waitText(degraded,"#discoveryEventCount","2 találat");
 record(suite,"calendar-retry-keeps-real-feed-results",await visiblePaths(degraded,"#discoveryEventsList li a"),[route.eventA,route.eventD]);
 await degraded.close();
}

async function home(context,suite) {
 const page=await open(context,"/");
 await inventory(page,suite,["discoveryQuery","discoveryCountry","discoveryCity","discoveryCategory","discoveryWhen","globalSearch","organizationCountry","organizationType","organizationSearch","globalCalendarCountry","globalCalendarSearch","worldCoverageFilter"],"main");
 await revealHomeSection(page,"atlasBrowse");
 const q=page.locator("#globalSearch"), options=page.locator("#globalSearchSuggestions [role=option]");
 for(const [input,label,dest] of [
  ["  Ausztria  ","Ausztria",route.at],
  ["beCs","Wien",route.at+"?city=wien"],
  ["diofa muhely","Diófa Műhely",route.primary],
  ["kezmuves","Kézműves",route.at+"?q=k%C3%A9zm%C5%B1ves"],
  ["diofa iskola","Diófa Iskola",route.educationA],
  ["diofa muhely program","Diófa Műhely program",route.eventA],
  ["marai sandor","Márai Sándor","/wikipedia/#marai-sandor"]
 ]) {
  await q.fill(input);
  const opted = options.filter({has:page.locator("strong",{hasText:new RegExp("^"+label+"$")})}).first();
  await opted.waitFor({state:"visible",timeout:8000});
  await q.press("ArrowDown");
  const current = await q.getAttribute("aria-activedescendant");
  record(suite,"active-option-"+label, Boolean(current) && await page.locator("#"+current).getAttribute("aria-selected")==="true");
  if (await opted.getAttribute("id")===current) await q.press("Enter");
  else await opted.click();
  const want=new URL(dest,base);
  await page.waitForURL(u=>u.pathname===want.pathname&&u.search===want.search&&u.hash===want.hash,{timeout:8000});
  record(suite,"suggestion-route-"+label,page.url(),want.href);
  record(suite,"suggestion-main-"+label,await page.locator("main").count(),1);
  await page.goto(base+"/",{waitUntil:"domcontentloaded"});
  await revealHomeSection(page,"atlasBrowse");
  await page.locator("#globalSearch").waitFor();
 }
 await q.fill("maR lejart");
 await waitText(page,"#globalSearchSuggestions","Nincs elérhető találat");
 record(suite,"expired-not-suggested",await options.count(),0);
 await q.fill("Ausztria");
 await options.first().waitFor();
 await q.press("Escape");
 record(suite,"keyboard-dismiss",await q.getAttribute("aria-expanded"),"false");
 record(suite,"keyboard-active-cleared",await q.getAttribute("aria-activedescendant"),null);
 await q.fill("   ");
 record(suite,"whitespace-search-dismiss",await page.locator("#globalSearchSuggestions").isVisible(),false);
 await page.goto(base+"/?q=Ausztria",{waitUntil:"domcontentloaded"});
 await revealHomeSection(page,"atlasBrowse");
 await options.first().waitFor({timeout:8000});
 record(suite,"home-search-deep-query",await q.inputValue(),"Ausztria");
 await q.press("Escape");
 const directory=page.locator(".country-directory");
 if(await directory.getAttribute("open")===null) await directory.locator("summary").click();
 await page.locator("#worldCountryList a").first().waitFor({timeout:8000});
 record(suite,"registry-directory-count",await page.locator("#worldCountryList a").count(),249);
 record(suite,"registry-liechtenstein-target",await page.locator('#worldCountryList a[href="countries/li/"]').count(),1);

 await revealHomeSection(page,"directoryBrowse");
 const oq=page.locator("#organizationSearch"), oc=page.locator("#organizationCountry"), ot=page.locator("#organizationType");
 const orgCards=page.locator("#organizationDirectory article");
 await oq.focus();
 await page.waitForFunction(()=>document.querySelector("#organizationType")?.options.length>1,null,{timeout:8000});
 const resetOrg=async()=>{await page.locator("#organizationReset").click();};
 const globalOrgCount=async()=>count(await page.locator("#organizationCount").textContent());
 const orgPaths=()=>visiblePaths(page,"#organizationDirectory h3 a");
 const orgCases=[
  [[],indexItems.filter(x=>x.type==="organization").length],
  [[["country","at"]],30],
  [[["type","Kultúra"]],3],
  [[["query"," dIÓfA "]],4],
  [[["country","at"],["type","Kultúra"],["query","diofa muhely"]],2],
  [[["country","es"],["type","Sport"],["query","diofa"]],0]
 ];
 for(const [input,want] of orgCases){
  await resetOrg();
  for(const [k,v] of input){
   if(k==="query") await oq.fill(v);
   else await (k==="country"?oc:ot).selectOption(v);
  }
  record(suite,"org-combo-"+JSON.stringify(input),await globalOrgCount(),want);
  record(suite,"org-visible-"+JSON.stringify(input),await orgCards.count(),Math.min(want,24));
  record(suite,"org-empty-"+JSON.stringify(input),await page.locator("#organizationEmpty").isVisible(),want===0);
 }
 await resetOrg();
 await ot.selectOption("Mintatípus");
 record(suite,"org-more-first-page",await orgCards.count(),24);
 await page.locator("#organizationMore").click();
 record(suite,"org-more-second-page",await orgCards.count(),26);
 const more=page.locator("#organizationMore");
 record(suite,"org-more-is-marked-hidden-at-end",await more.evaluate(e=>e.hidden));
 record(suite,"org-more-not-visible-at-end",await more.isVisible(),false);
 await resetOrg();
 record(suite,"org-reset-inputs",[await oq.inputValue(),await oc.inputValue(),await ot.inputValue()],["","",""]);
 await oc.selectOption("at"); await ot.selectOption("Kultúra"); await oq.fill("Diófa Műhely");
 record(suite,"org-targets",sorted(await orgPaths()),sorted([route.primary,route.cityB]));
 await targets(page,suite,await orgPaths());
 await oq.fill("muhely diofa");
 record(suite,"global-directory-word-order",await globalOrgCount(),2);
 record(suite,"global-directory-word-order-targets",sorted(await orgPaths()),sorted([route.primary,route.cityB]));
 await revealHomeSection(page,"calendarBrowse");
 const cq=page.locator("#globalCalendarSearch"), cc=page.locator("#globalCalendarCountry");
 await cq.focus();
 await page.waitForFunction(()=>document.querySelector("#globalCalendarCountry")?.options.length>=3,null,{timeout:8000});
 const paths=()=>visiblePaths(page,"#globalCalendarGrid article a");
 for(const [country,query,got] of [
  ["","",[route.eventA,route.eventB,route.eventD]],
  ["at","",[route.eventA,route.eventB]],
  ["","koris terem",[route.eventA,route.eventD]],
  ["at","koris terem",[route.eventA]],
  ["de","koris terem",[route.eventD]],
  ["de","boroka",[]],
  ["","mar lejart",[]]
 ]) {
  await cc.selectOption(country); await cq.fill(query);
  const expected=sorted(got.map(p=>new URL(p,base).pathname));
  record(suite,"calendar-combo-"+country+"-"+query,sorted(await paths()),expected);
  record(suite,"calendar-count-"+country+"-"+query,count(await page.locator("#globalCalendarCount").textContent()),expected.length);
  record(suite,"calendar-empty-"+country+"-"+query,await page.locator("#globalCalendarEmpty").isVisible(),expected.length===0);
 }
 await cq.fill(""); await cc.selectOption("");
 record(suite,"calendar-manually-cleared",await paths().then(p=>p.length),3);
 await page.close();
}

const widgetValues=["wien","Wien","becsi-magyar-iskola","Kézműves",countryEvents[2].id,"Atlas Próba","Kőris tér","Diófa Műhely"];
const valid = (row, opt, ctx) => {
 const [reg,city,org,activity,program,contact,address,q] = opt;
 if (reg && row.region!==reg || city && row.city!==city) return false;
 if (ctx==="org" && (org && row.id!==org || activity && !row.activities.includes(activity) || program && row.id!==orgs[0].id || contact && row.contactName!==contact)) return false;
 if (ctx==="edu" && (org && row.parentOrganizationId!==org || program || activity || contact && orgs.find(o=>o.id===row.parentOrganizationId)?.contactName!==contact)) return false;
 if (ctx==="event" && (org && row.organizerId!==org || program && row.id!==program || activity || contact && orgs.find(o=>o.id===row.organizerId)?.contactName!==contact)) return false;
 if (address && row.address!==address) return false;
 if (q && !row.name.includes(q)) return false;
 return true;
};

async function country(context,suite) {
 const page=await open(context,route.at);
 await waitText(page,"#countryDirectoryCount","közvetlen találat");
 await inventory(page,suite,countryControls,"#kereso");
 const baseCounts = await page.evaluate(()=>[...document.querySelectorAll("#countryOrgGrid article,#countryEducationGrid article,#countryEventGrid article")].length);
 record(suite,"baseline-rendered-count",baseCounts,8);
 const truth={org:orgs,edu:education,event:countryEvents.slice(1)};
 const sample = await page.evaluate(({knobs, values})=>{
  const field = name=>document.getElementById("country"+name);
  const eventType = i=>i<5?"change":"input";
  const get=(id)=>Array.from(document.querySelectorAll(id+" article a[href]")).filter(a=>!a.href.includes("example.invalid")&&/^organizations\/|^education\/|^events\//.test(a.getAttribute("href"))).map(a=>decodeURIComponent(a.getAttribute("href")).split("/").at(-1).replace(/\.html$/,"")).sort();
  const preview=()=>[...document.querySelectorAll("#countryDirectoryResults a[href]")].map(a=>decodeURIComponent(a.getAttribute("href"))).sort();
  return Array.from({length:1<<knobs.length},(_,mask)=>{
    for (const [i,key] of knobs.entries()) {
     const f=field(key); f.value = mask&(1<<i) ? values[i] : "";
     f.dispatchEvent(new Event(eventType(i), {bubbles:true}));
    }
    const ct = id=>parseInt(document.getElementById(id).textContent,10);
    return {mask, org:get("#countryOrgGrid"), edu:get("#countryEducationGrid"), event:get("#countryEventGrid"), preview:preview(),
      counts:[ct("countryOrgCount"),ct("countryEducationCount"),ct("countryEventCount"),ct("countryDirectoryCount")],
      values:knobs.map(k=>field(k).value)};
  });
 },{knobs,values:widgetValues});
 let matrixFailures=0;
 for(const {mask,values,org,edu,event:ev,preview,counts} of sample) {
   const expectedValues=widgetValues.map((v,i)=>mask&(1<<i)?v:"");
   const eligible = Object.fromEntries(Object.entries(truth).map(([k,rows])=>[k,rows.filter(x=>valid(x,expectedValues,k)).map(x=>x.id).sort()]));
   const wantPreview=sorted([...eligible.org.map(id=>"organizations/"+id+".html"),...eligible.edu.map(id=>"education/"+id+".html"),...eligible.event.map(id=>"events/"+id+".html")]);
   const actual = {org,edu,event:ev,preview,counts,values}, want={...eligible, preview:wantPreview, counts:[eligible.org.length,eligible.edu.length,eligible.event.length,wantPreview.length],values:expectedValues};
   if(!equal(actual,want)){
    matrixFailures++;
    if(matrixFailures<=16) record(suite,"country-mask-"+mask,actual,want);
   }
 }
 suite.matrix={total:sample.length,pass:sample.length-matrixFailures,failed:matrixFailures,failuresDetailCapped:16,semantics:{
   shared:["region","city","address","query","activity","contact"], organization:["organization","program"],
   event:["organization","program"], education:["organization via parentOrganizationId","exclude when a program is selected"]
 }};
 record(suite,"country-matrix-failures",matrixFailures,0);
 await page.locator("#countryReset").click();
 await page.locator("#countryRegion").selectOption("niederoesterreich");
 record(suite,"region-dependent-cities",await page.locator("#countryCity option").evaluateAll(els=>els.map(x=>x.value)),["","Baden"]);
 record(suite,"region-dependent-orgs",await page.locator("#countryOrganization option").evaluateAll(els=>els.map(x=>x.value)),["","amaped-baden"]);
 record(suite,"region-dependent-program",await page.locator("#countryProgram option").evaluateAll(els=>els.map(x=>x.value)),["",countryEvents[3].id]);
 await page.locator("#countryReset").click();
 await page.locator("#countryContact").fill("Atlas Próba");
 const independent=[await page.locator("#countryEducationGrid article").count(),await page.locator("#countryEventGrid article").count()];
 record(suite,"contact-follows-linked-organizers",independent,[1,1]);
 await page.locator("#countryReset").click();
 await page.locator("#countryActivity").selectOption("Kézműves");
 const activityRelated=await visiblePaths(page,"#countryEventGrid article a[href^='events/']");
 record(suite,"activity-does-not-inherit-all-organizer-activities",activityRelated,[]);
 await page.locator("#countryReset").click();
 const expectedPaths=[route.primary,route.alternate,route.cityB,route.educationA,route.educationB,route.eventA,route.eventB,route.eventC];
 const rendered=await visiblePaths(page,"#countryDirectoryResults a[href]");
 record(suite,"country-profile-destinations",sorted(rendered),sorted(expectedPaths));
 await targets(page,suite,rendered);
 await page.goto(base+route.at+"?city=wien&q=Diofa%20Muhely",{waitUntil:"domcontentloaded"});
 await waitText(page,"#countryDirectoryCount","közvetlen találat");
 record(suite,"deep-link-values",[await page.locator("#countryCity").inputValue(),await page.locator("#countryQuery").inputValue()],["Wien","Diofa Muhely"]);
 record(suite,"deep-link-results",sorted(await visiblePaths(page,"#countryDirectoryResults a[href]")),sorted([route.primary,route.educationA,route.eventA]));
 await page.locator("#countryReset").click();
 record(suite,"country-reset-all-controls",await page.locator("#kereso input,#kereso select").evaluateAll(els=>els.map(e=>e.value)),Array(8).fill(""));
 record(suite,"country-reset-removes-deep-params",new URL(page.url()).search,"");
 await page.goto(base+route.at+"?city=Nincs%20ilyen%20hely",{waitUntil:"domcontentloaded"});
 await waitText(page,"#countryDirectoryCount","közvetlen találat");
 record(suite,"invalid-city-does-not-select-wrong-city",await page.locator("#countryCity").inputValue(),"");
 await page.locator("#countryQuery").fill("Műhely Diófa");
 record(suite,"country-query-reversed-all-types",[
  await page.locator("#countryOrgGrid article").count(),
  await page.locator("#countryEducationGrid article").count(),
  await page.locator("#countryEventGrid article").count()
 ],[2,1,2]);
 await page.route("**/data/countries/at/organizations.json",r=>r.fulfill({json:{
   states:[{id:"wien",name:"Bécs"}],
   organizations:Array.from({length:15},(_,i)=>({...orgs[0],id:"preview-"+i,name:"Próbaszervezet "+i}))
 }}));
 await page.goto(base+route.at,{waitUntil:"domcontentloaded"});
 await waitText(page,"#countryDirectoryCount","közvetlen találat");
 record(suite,"country-preview-count-separates-shown-from-total",[
   count(await page.locator("#countryDirectoryCount").textContent()),
   await page.locator("#countryDirectoryResults a[href]").count(),
   (await page.locator("#countryDirectoryCount").textContent()).includes("17 az előnézetben")
 ],[20,17,true]);
 await page.close();
}

async function wiki(context,suite) {
 const page=await open(context,"/wikipedia/#marai-sandor");
 await page.locator(".wiki-filters").waitFor();
 await inventory(page,suite,["wikiQuery","wikiKind","wikiCountry"],"main");
 const q=page.locator("#wikiQuery"), kind=page.locator("#wikiKind"), c=page.locator("#wikiCountry");
 const results=page.locator(".wiki-results [data-kind]:visible");
 record(suite,"wiki-anchor-target",await page.locator("#marai-sandor").isVisible());
 const optionTest=[
  ["marai sandor","deceased","us",["marai-sandor"]],
  ["marai sandor","living","us",[]],
  ["marai sandor","deceased","at",[]],
  ["bAnHaLmI norbert","living","at",["banhalmi-norbert"]],
  ["magyar iskola","organization","at",["at-becsi-magyar-iskola"]],
  ["magyar iskola","organization","us",[]],
  ["__no_match__","","",[]]
 ];
 for(const [search,k,iso,ids] of optionTest){
  await q.fill(search); await kind.selectOption(k); await c.selectOption(iso);
  record(suite,"wiki-combo-"+search+"-"+k+"-"+iso,await results.evaluateAll(els=>els.map(el=>el.id).sort()),ids);
  record(suite,"wiki-count-"+search+"-"+k+"-"+iso,count(await page.locator("#wikiCount").textContent()),ids.length);
  record(suite,"wiki-empty-"+search+"-"+k+"-"+iso,await page.locator("#wikiEmpty").isVisible(),!ids.length);
 }
 await q.fill(""); await kind.selectOption(""); await c.selectOption("");
 record(suite,"wiki-cleared-count",count(await page.locator("#wikiCount").textContent()),await results.count());
 const target=await page.locator('#at-becsi-magyar-iskola .wiki-links a[href^="/countries/"]').getAttribute("href");
 record(suite,"wiki-local-organization-target",new URL(target,page.url()).pathname,route.primary);
 await targets(page,suite,[new URL(target,page.url()).pathname]);
 await page.close();
}

async function errors(context,suite) {
 const homePage=await open(context,"/",[
  ["**/data/global-search-index.json",r=>r.fulfill({status:503,body:"test unavailable"})],
  ["**/data/global-events.json",r=>r.fulfill({status:503,body:"test unavailable"})]
 ]);
 await revealHomeSection(homePage,"directoryBrowse");
 await homePage.locator("#organizationSearch").fill("Diófa");
 await waitText(homePage,"#organizationCount","nem tölthetők be");
 record(suite,"search-error-not-no-results",[await homePage.locator("#organizationCount").getAttribute("role"),await homePage.locator("#organizationEmpty").isVisible()],["alert",false]);
 await revealHomeSection(homePage,"atlasBrowse");
 await homePage.locator("#globalSearch").fill("Diófa");
 await waitText(homePage,"#globalSearchSuggestions","átmenetileg nem érhető el");
 record(suite,"atlas-error-not-no-results",await homePage.locator("#globalSearchSuggestions [role=status]").count(),1);
 await revealHomeSection(homePage,"calendarBrowse");
 await homePage.locator("#globalCalendarSearch").fill("Diófa");
 await waitText(homePage,"#globalCalendarCount","nem tölthető be");
 record(suite,"calendar-error-not-no-results",[await homePage.locator("#globalCalendarCount").getAttribute("role"),await homePage.locator("#globalCalendarEmpty").isVisible()],["alert",false]);
 await homePage.unroute("**/data/global-search-index.json");
 await homePage.locator("#organizationSearch").fill("Diófa Műhely");
 await waitText(homePage,"#organizationCount","2 ellenőrzött találat");
 record(suite,"organization-retry",count(await homePage.locator("#organizationCount").textContent()),2);
 await homePage.unroute("**/data/global-events.json");
 await homePage.locator("#globalCalendarSearch").fill("Kőris terem");
 await waitText(homePage,"#globalCalendarCount","2 közelgő program");
 record(suite,"calendar-retry",count(await homePage.locator("#globalCalendarCount").textContent()),2);
 await homePage.close();
 const p=await open(context,route.at,[["**/data/countries/at/organizations.json",r=>r.fulfill({status:404})]]);
 await p.locator('p.country-status-banner[role="alert"]').waitFor();
 record(suite,"country-configured-dataset-error",(await p.locator("p.country-status-banner[role=alert]").textContent()).includes("A szűrők most nem tölthetők be"));
 record(suite,"country-outage-retains-generated-directory",await p.locator("#countryOrgGrid article").count()>100);
 record(suite,"country-outage-labels-filter-unavailability",await p.locator("#countryRegion").isDisabled());
 await p.close();
 const missing=await open(context,"/countries/li/");
 await waitText(missing,".country-status-banner","még nincs közzétett adat");
 record(suite,"country-expected-unlisted-dataset-is-not-failure",await missing.locator('p.country-status-banner[role="alert"]').count(),0);
 await missing.close();
}

try {
 for(const width of widths) {
   for(const [name,run] of Object.entries({discovery,home,country,wiki,errors})) {
     const suite={name,width,cases:[]}; report.suites.push(suite);
     const ctx=await browser.newContext({viewport:{width,height:width===320 ? 844 : 1000},hasTouch:width===320});
     ctx.setDefaultTimeout(9000);
     await ctx.addInitScript(()=>localStorage.setItem("dorapp_analytics_consent","denied"));
     await ctx.route("**/*",route=>{
       const u=new URL(route.request().url());
       if(u.origin!==base) return route.abort();
       if(fixtures.has(u.pathname)) return route.fulfill({json:fixtures.get(u.pathname)});
       return route.continue();
     });
     try { await run(ctx,suite); }
     catch(error){ record(suite,"completed",String(error.message).split("\n")[0].slice(0,240),"completed"); }
     finally{ await ctx.close(); }
   }
 }
 const fallback={name:"discoveryNoScript",width:320,cases:[]};report.suites.push(fallback);
 const offline=await browser.newContext({javaScriptEnabled:false,viewport:{width:320,height:844}});
 try{
   const page=await offline.newPage();
   await page.goto(base+"/",{waitUntil:"domcontentloaded"});
   record(fallback,"main-search-form-not-inert-without-javascript",await page.locator("#discoveryForm").isVisible(),false);
   record(fallback,"austria-and-netherlands-available-without-javascript",await page.locator("#discoveryFallback a").evaluateAll(anchors=>anchors.slice(0,2).map(a=>a.pathname)),["/countries/at/","/countries/nl/"]);
   await page.locator("#discoveryFallback").getByRole("link",{name:"Hollandia"}).click();
   record(fallback,"country-fallback-works",new URL(page.url()).pathname,"/countries/nl/");
 }catch(error){record(fallback,"completed",String(error.message).split("\n")[0].slice(0,240),"completed");}
 finally{await offline.close();}
} finally { await browser.close(); }
report.summary = {
 suites: report.suites.length, cases: report.suites.reduce((n,s)=>n+s.cases.length,0),
 matrixCombinations: report.suites.reduce((n,s)=>n+(s.matrix?.total||0),0),
 strictFailures: report.strictFailures.length, findings:report.findings.length
};
const artifact = process.env.DORAPP_SEARCH_AUDIT_OUTPUT || "artifacts/search-relations-report.json";
await fs.mkdir(path.dirname(artifact),{recursive:true});
await fs.writeFile(artifact,JSON.stringify(report,null,2)+"\n");
console.log(JSON.stringify(report.summary));
if(report.strictFailures.length){
 console.error(JSON.stringify(report.strictFailures.slice(0,12),null,2));
 process.exitCode=1;
}
if(process.argv.includes("--strict-findings") && report.findings.length) process.exitCode=1;

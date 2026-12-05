import { upcomingEvent, compareEvents, localEventLabel } from "./event-time.mjs";

export const fold = value => String(value ?? "").normalize("NFKD").replace(/\p{M}/gu, "")
  .toLocaleLowerCase("hu").replace(/ß/g,"ss").replace(/[^\p{L}\p{N}]+/gu, " ").trim();

const groups = [
  ["Wien","Bécs","Becs","Vienna"], ["Bruxelles","Brüsszel","Brussels","Brussel"],
  ["Oberwart","Felsőőr"], ["Graz","Grác"], ["London","Londra"],
  ["München","Munich"], ["Köln","Cologne"], ["Paris","Párizs"],
  ["Roma","Rome","Róma"], ["Praha","Prague","Prága"],
  ["Warszawa","Warsaw","Varsó"], ["Amsterdam","Amszterdam"],
  ["Den Haag","The Hague","Hága"], ["Rotterdam"], ["København","Copenhagen","Koppenhága"],
  ["Helsinki","Helsingfors"], ["Reykjavík","Reykjavik"], ["Zürich","Zurich"],
  ["Genève","Geneva","Genf"], ["New York","New York City","NYC"], ["Budapest"]
];
const cityAliases = new Map(groups.flatMap(group => group.map(alias => [fold(alias), group.map(fold)])));
const nationAliases = {at:"Ausztria Austria Österreich",us:"USA Amerikai Egyesült Államok United States",
  gb:"UK Egyesült Királyság Nagy Britannia United Kingdom", de:"Németország Germany Deutschland",
  nl:"Hollandia Netherlands Nederland",be:"Belgium België Belgique",dk:"Dánia Denmark Danmark",
  ca:"Kanada Canada",ch:"Svájc Schweiz Suisse Switzerland",fr:"Franciaország France",hu:"Magyarország Hungary",
  is:"Izland Iceland Ísland",es:"Spanyolország Spain España",it:"Olaszország Italy Italia",cl:"Chile"};
const aliasesFor = city => cityAliases.get(fold(city)) || [fold(city)];
const collate = new Intl.Collator("hu");

function tokensMatch(text, query) {
  const tokens = fold(query).split(" ").filter(Boolean);
  return tokens.every(token => token.length <= 2 ? (" "+text+" ").includes(" "+token+" ") : text.includes(token));
}
function safeHref(href) {
  return typeof href === "string" && /^\/?countries\/[a-z]{2}\/(?:organizations|education|events)\/(?:[A-Za-z0-9._~-]|%[A-Fa-f0-9]{2})+\.html$/.test(href) ? href : "";
}
function categoryRows(row) {
  const fields = row.categories?.length ? row.categories : row.category ? [row.category] : [];
  return fields.map((x,i) => typeof x === "string" ? {id:row.categoryIds?.[i] || x,label:x} : {id:x?.id,label:x?.label || x?.name || x?.id})
    .filter(x => x.id && x.label);
}
const countryText = (row,nations) => {
  const country=nations.get(row.country);
  return [row.country,row.countryLabel,nationAliases[row.country],country?.iso3,...Object.values(country?.name || {})].join(" ");
};

export function discover(organizations, events, queries={}, now=Date.now(), countries=[]) {
  const nations=new Map(countries.map(c => [c.iso2,c]));
  const [lane,id] = String(queries.category || "").split(/:(.*)/s);
  const city = fold(queries.city);
  const query = fold(queries.q);
  if (!(query || city || queries.country || id)) return {organizations:[],events:[]};
  const matchCity = row => !city || [row.city,...(row.serviceCities || [])].some(place => aliasesFor(place).some(a => a && (a === city || tokensMatch(a,city) && !cityAliases.has(city))));
  const matchBasics = (row,kind) => safeHref(row.href) && (!queries.country || row.country === queries.country)
    && matchCity(row) && (!id || lane === kind && categoryRows(row).some(x => fold(x.id) === id));
  const haystack = (row) => fold([row.search,row.label,row.name,row.city,...aliasesFor(row.city),countryText(row,nations),
    row.category,row.entityType,row.venue,row.organizer,row.region,row.address,row.startDate,
    ...(row.addresses || []),...(row.serviceCities || []).flatMap(aliasesFor),
    ...categoryRows(row).flatMap(x=>[x.id,x.label])].filter(Boolean).join(" "));
  const matchingOrgs=organizations.filter(row=>matchBasics(row,"org") && tokensMatch(haystack(row),query)).sort((a,b)=>{
    const score = row => !query ? 0 : fold(row.label) === query ? 3 : fold(row.label).startsWith(query) ? 2 : tokensMatch(fold(row.label),query) ? 1 : 0;
    return score(b)-score(a) || collate.compare(a.label,b.label);
  });
  const matchingEvents=events.filter(row=>upcomingEvent(row,now) && matchBasics(row,"event") && tokensMatch(haystack(row),query))
    .sort((a,b)=>compareEvents(a,b)||collate.compare(a.name,b.name));
  return {organizations:matchingOrgs,events:matchingEvents};
}

const pageSize = 10;
const limitInput = value => String(value || "").trim().slice(0,160);
function node(tag,text){const n=document.createElement(tag);if(text)n.textContent=text;return n;}
function renderRows(root, rows, type, limit, increment, error) {
  root.replaceChildren();
  if (error) {root.append(node("p",type==="org" ? "A szervezeti adatok most nem tölthetők be." : "A programnaptár most nem tölthető be."));return;}
  if (!rows.length) {root.append(node("p",type==="org" ? "Nincs találat a közzétett szervezeti adatlapok között." : "Nincs találat a közzétett közelgő programok között."));return;}
  const list=node("ul");
  for (const row of rows.slice(0,limit)) {
    const item=node("li"), heading=node("h4"), anchor=node("a",row.label || row.name);
    anchor.href=safeHref(row.href);
    heading.append(anchor);
    item.append(heading);
    const details=type==="org" ? [row.city,row.countryLabel,categoryRows(row).map(x=>x.label).join(" / ") || row.entityType] :
      [localEventLabel(row.startDate || row.date),row.city,row.countryLabel,row.venue];
    item.append(node("p",details.filter(Boolean).join(" · ")));
    const description=type==="org" ? (row.addresses || []).slice(0,2).join(" · ") || row.address || row.summary : [row.address,row.organizer].filter(Boolean).join(" · ");
    if (description) item.append(node("p",description));
    list.append(item);
  }
  root.append(list);
  if(rows.length>limit){const more=node("button","További találatok ("+(rows.length-limit)+")");more.type="button";more.className="btn";more.addEventListener("click",increment);root.append(more);}
}
const urlDefaults = new URLSearchParams(typeof location === "undefined" ? "" : location.search);
function inputs(form) {
  const values = new FormData(form);
  return {q:limitInput(values.get("q")),city:limitInput(values.get("city")),country:values.get("country"),category:values.get("category")};
}
const cache=new Map();
function readRows(path,key){
  if(!cache.has(path)) cache.set(path,fetch(path).then(r=>{if(!r.ok) throw Error(path);return r.json();}).then(o=>{
    if(!Array.isArray(o[key])) throw Error(path);
    return o[key];
  }).catch(err=>{cache.delete(path);throw err;}));
  return cache.get(path);
}
const getIndex=()=>readRows("data/global-search-index.json","items");
const getEvents=()=>readRows("data/global-events.json","events");
const getCountries=()=>readRows("data/global.json","countries");
const countryName=c=>c.name?.hu || c.name?.en || c.iso2?.toUpperCase();
const eventKey=e=>e.country+"/"+e.id;

function setup(){
  const byId=id=>document.getElementById(id);
  const form=byId("discoveryForm");if(!form)return;
  const query=byId("discoveryQuery"), city=byId("discoveryCity"), country=byId("discoveryCountry"),
    category=byId("discoveryCategory"), clear=byId("discoveryClear"), area=byId("discoveryResults"), status=byId("discoveryStatus"),
    orgSection=byId("discoveryOrganizations"), eventSection=byId("discoveryEvents");
  const filterPanel=byId("discoveryFilters"), filterToggle=byId("discoveryFiltersToggle");
  const mobile=matchMedia("(max-width:760px)");
  let filtersExpanded=!!(urlDefaults.get("country") || urlDefaults.get("city") || urlDefaults.get("category"));
  const syncFilterPanel=()=>{
    if(!filterPanel || !filterToggle)return;
    const expanded=!mobile.matches || filtersExpanded;
    filterToggle.hidden=!mobile.matches;
    if(!expanded && filterPanel.contains(document.activeElement))filterToggle.focus();
    filterToggle.setAttribute("aria-expanded",String(expanded));
    (filterToggle.querySelector("[data-filter-label]") || filterToggle).textContent=expanded ? "Szűrők bezárása" : "Szűrők";
    filterPanel.hidden=!expanded;
  };
  filterToggle?.addEventListener("click",()=>{filtersExpanded=!filtersExpanded;syncFilterPanel();});
  mobile.addEventListener("change",syncFilterPanel);
  syncFilterPanel();
  let session=0, results, errors, counts, filters, timer, loadedCountries=[], categoriesLoaded=false;
  const updateCountryOptions=rows=>{
    if(country.options.length>1)return;
    for(const c of [...rows].filter(c=>c.iso2).sort((a,b)=>collate.compare(countryName(a),countryName(b)))){
      country.add(new Option(countryName(c),c.iso2));
    }
  };
  const registerCountries=rows=>{loadedCountries=rows;updateCountryOptions(rows);return rows;};
  window.addEventListener("dorapp:registry",event=>{if(Array.isArray(event.detail))registerCountries(event.detail);});
  const loadCountries=()=>loadedCountries.length ? Promise.resolve(loadedCountries) : getCountries().then(registerCountries);
  function renderOptions(organizations, events){
    const value=category.value;
    for(const g of category.querySelectorAll("optgroup"))g.remove();
    for(const [lane,label,rows] of [["org","Szervezetek",organizations],["event","Programok",events]]){
      const options=new Map(rows.flatMap(r=>categoryRows(r).map(x=>[fold(x.id),x.label])));
      if(!options.size)continue;
      const group=node("optgroup");group.label=label;
      for(const [id,title] of [...options].sort((a,b)=>collate.compare(a[1],b[1]))) group.append(new Option(title,lane+":"+id));
      category.append(group);
    }
    if ([...category.options].some(option=>option.value===value)) category.value=value;
  }
  function show(){
    const only=filters.category.split(":")[0];
    orgSection.hidden=only==="event";
    eventSection.hidden=only==="org";
    for(const [type,rows,key,singular] of [["org",results.organizations,"discoveryOrganizationsList","discoveryOrganizationCount"],["event",results.events,"discoveryEventsList","discoveryEventCount"]]){
      byId(singular).textContent=errors[type]?"":rows.length+" találat";
      renderRows(byId(key), rows, type, counts[type], ()=>{
        const previous=counts[type];counts[type]+=pageSize;show();
        byId(key).querySelectorAll("li a")[previous]?.focus({preventScroll:true});
      }, errors[type]);
    }
  }
  async function search(){
    clearTimeout(timer);
    const mySession=++session;
    const values=inputs(form);
    const meaningful=!!(fold(values.q) || fold(values.city) || values.country || values.category);
    area.hidden=!meaningful;
    clear.hidden=!meaningful;
    if(!meaningful){area.removeAttribute("aria-busy");status.textContent="";return;}
    orgSection.hidden=true; eventSection.hidden=true;
    area.setAttribute("aria-busy","true");status.textContent="Keresés a közzétett adatokban…";
    const [index, calendar, registry] = await Promise.allSettled([getIndex(),getEvents(),loadCountries()]);
    if(mySession!==session)return;
    const rawIndex=index.value || [];
    const orgs=rawIndex.filter(x=>x.type==="organization");
    const programmed=new Map(rawIndex.filter(x=>x.type==="program").map(x=>[eventKey(x),x]));
    const allEvents=new Map((calendar.value || []).map(x=>[eventKey(x),{...x, search:programmed.get(eventKey(x))?.search}]));
    const events=[...allEvents.values()];
    renderOptions(orgs,events.filter(e=>upcomingEvent(e)));
    categoriesLoaded=index.status==="fulfilled" && calendar.status==="fulfilled";
    results=discover(orgs,events,values,Date.now(),registry.value || loadedCountries);
    filters=values;counts={org:pageSize,event:pageSize};errors={org:index.status==="rejected",event:calendar.status==="rejected"};
    area.removeAttribute("aria-busy");
    const pieces = [];
    if (!values.category?.startsWith("event:") && !errors.org) pieces.push(results.organizations.length+" szervezeti vagy oktatási adatlap");
    if (!values.category?.startsWith("org:") && !errors.event) pieces.push(results.events.length+" közelgő program");
    if(errors.org || errors.event) pieces.push("Az egyik vagy mindkét adatforrás átmenetileg nem elérhető. A Keresés gombbal újrapróbálhatod.");
    status.textContent=pieces.join(" · ");
    show();
  }
  form.addEventListener("submit",event=>{event.preventDefault();void search();});
  for(const field of [query,city])field.addEventListener("input",()=>{
    ++session;clearTimeout(timer);timer=setTimeout(search,220);
  });
  country.addEventListener("change",()=>{void search();});
  category.addEventListener("change",()=>{void search();});
  country.addEventListener("focus",()=>{void loadCountries().catch(()=>{});});
  category.addEventListener("focus",()=>{
    if(categoriesLoaded)return;
    Promise.allSettled([getIndex(),getEvents()]).then(([o,e])=>{
      if(!categoriesLoaded)renderOptions((o.value||[]).filter(x=>x.type==="organization"),(e.value||[]).filter(x=>upcomingEvent(x)));
    });
  });
  clear.addEventListener("click",()=>{form.reset();query.value="";city.value="";query.focus();void search();});
  document.querySelectorAll("[data-discovery-query]").forEach(link=>link.addEventListener("click",event=>{
    if(event.button!==0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)return;
    event.preventDefault();
    query.value=limitInput(link.dataset.discoveryQuery);
    category.value="";
    query.focus({preventScroll:true});
    void search();
  }));
  document.querySelectorAll("[data-discovery-focus]").forEach(el=>el.addEventListener("click",()=>requestAnimationFrame(()=>query.focus({preventScroll:true}))));
  function restoreBrowseAnchor(){
    const ids = {atlasBrowse:"atlasBrowse",vilag:"atlasBrowse",directoryBrowse:"directoryBrowse",szervezetek:"directoryBrowse",calendarBrowse:"calendarBrowse",programnaptar:"calendarBrowse"};
    const key=location.hash.slice(1);
    const target=Object.hasOwn(ids,key) && byId(ids[key]);
    if(target){
      if(target.tagName==="DETAILS")target.open=true;
      requestAnimationFrame(()=>byId(key)?.scrollIntoView({block:"start"}));
    }
  }
  document.querySelectorAll('a[href="#atlasBrowse"],a[href="#directoryBrowse"],a[href="#calendarBrowse"]').forEach(el=>{
    el.addEventListener("click",()=>{const details=byId(el.hash.slice(1));if(details?.tagName==="DETAILS")details.open=true;});
  });
  window.addEventListener("hashchange",restoreBrowseAnchor);restoreBrowseAnchor();
  query.value=limitInput(urlDefaults.get("q"));city.value=limitInput(urlDefaults.get("city"));
  const initialCategory=limitInput(urlDefaults.get("category"));
  const hasDefaults = !!(query.value || city.value || urlDefaults.get("country") || initialCategory);
  if(hasDefaults)void loadCountries().then(async()=>{
    const initial=urlDefaults.get("country");
    if(initial && [...country.options].some(o=>o.value===initial))country.value=initial;
    if(initialCategory){
      const [index,calendar]=await Promise.allSettled([getIndex(),getEvents()]);
      renderOptions((index.value || []).filter(x=>x.type==="organization"),(calendar.value || []).filter(event=>upcomingEvent(event)));
      if([...category.options].some(option=>option.value===initialCategory))category.value=initialCategory;
    }
    if(query.value || city.value || country.value || category.value)void search();
  }).catch(()=>{if(query.value || city.value)void search();});
}
if(typeof document!=="undefined")setup();

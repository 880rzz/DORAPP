let eventTime;
const SHOWCASE_PAINT = {fill:"#4B8267", hover:"#35654E"};
const COMPLETION_STATES = new Set(["reviewed", "verified-zero"]);
const COVERAGE = {
  reviewed: {label:"Áttekintett ország", css:"ready", fill:"#8CA994", hover:"#6E9078"},
  "verified-zero": {label:"Dokumentáltan nincs igazolt találat", css:"zero", fill:"#B97A6B", hover:"#A66456"},
  "in-progress": {label:"Kutatás alatt", css:"building", fill:"#C9B58D", hover:"#B59C6E"},
  untouched: {label:"Még nem kutatott", css:"unresearched", fill:"#DDDCD5", hover:"#C6C8BE"}
};
const REVIEW_CATEGORIES = ["associations-and-umbrellas","informal-communities","nurseries-and-schools",
  "universities-and-student-groups","folk-dance-music-choirs-theatre","scouts","churches-and-religious-services",
  "family-youth-senior-groups","media-and-publications","libraries-book-clubs",
  "private-organizers-recurring-initiatives","host-institutions-with-Hungarian-services"];
const ZERO_CATEGORIES = ["organizations","education","media","religious","scouting","cultural","events","historical"];
const completionByIso = new Map();
const TYPE_LABELS = {
  country: "Ország",
  city: "Város",
  organization: "Szervezet",
  activity: "Tevékenység",
  program: "Program",
  person: "Személy · Wikipédia"
};

let registry = {countries:[]};
let searchIndex = {items:[]};
let globalEvents = {events:[]};
let activeSuggestions = [];
let activeIndex = -1;
let organizationLimit = 24;

const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m]));
const normalize = (v) => String(v ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("hu").trim();

function countryLabel(c){
  const n = c.name || {};
  return n.hu || n.en || String(c.iso2 || "").toUpperCase();
}

const positiveCount = value => Number.isSafeInteger(value) && value > 0;
const validAuditDate = value => typeof value === "string" && /^\d{4}-\d{2}-\d{2}/.test(value) && Number.isFinite(Date.parse(value));
const orgCount = country => positiveCount(country.counts?.organizations) ? country.counts.organizations : 0;
const hasPublishedRecord = country => ["organizations","activities","entities","events","education"].some(key => positiveCount(country.counts?.[key]));
const reviewedRow = row => typeof row?.status === "string" && /^reviewed(?:$|-)/.test(row.status);
const sourceUrl = source => {
  const url = typeof source === "string" ? source : source?.url;
  try {
    let parsed = new URL(url);
    return ["https:", "http:"].includes(parsed.protocol) ? parsed.href : "";
  } catch (_) { return ""; }
};

function validCompletion(country, evidence){
  if(evidence?.country !== country.iso2 || evidence.status !== country.researchStatus) return false;
  if(!Array.isArray(evidence.coverage) || !evidence.coverage.length || !evidence.coverage.every(reviewedRow)) return false;
  if(evidence.unresolvedStrongCandidates != null &&
     (!Array.isArray(evidence.unresolvedStrongCandidates) || evidence.unresolvedStrongCandidates.length)) return false;
  if(evidence.regionalCoverage != null &&
     (!Array.isArray(evidence.regionalCoverage) || !evidence.regionalCoverage.every(reviewedRow))) return false;

  const zero = country.researchStatus === "verified-zero";
  const categories = new Set(evidence.coverage.map(row => row.category));
  if(!(zero ? ZERO_CATEGORIES : REVIEW_CATEGORIES).every(category => categories.has(category))) return false;
  if(zero){
    const negative = evidence.negativeEvidence || {};
    const sources = Array.isArray(negative.sources) ? new Set(negative.sources.map(sourceUrl).filter(Boolean)) : new Set();
    return !hasPublishedRecord(country) && !evidence.canonicalOrganizationIds?.length &&
      !evidence.canonicalEducationIds?.length && sources.size >= 2 &&
      typeof negative.queryScope === "string" && !!negative.queryScope.trim() &&
      typeof negative.method === "string" && !!negative.method.trim() &&
      validAuditDate(negative.checkedAt) && validAuditDate(negative.nextReviewAt) &&
      Date.parse(negative.nextReviewAt) >= Date.parse(negative.checkedAt);
  }
  return validAuditDate(evidence.assessedAt) &&
    Array.isArray(evidence.canonicalOrganizationIds) && Array.isArray(evidence.canonicalEducationIds) &&
    evidence.canonicalOrganizationIds.length === orgCount(country) &&
    evidence.canonicalEducationIds.length === (country.counts?.education || 0) &&
    hasPublishedRecord(country);
}

function countryCoverage(country){
  const reported = country.researchStatus;
  const evidence = completionByIso.get(country.iso2);
  if(COMPLETION_STATES.has(reported) && validCompletion(country, evidence)) return reported;
  if(reported === "researching" || reported === "partial" || COMPLETION_STATES.has(reported) ||
     validAuditDate(country.lastResearchAttemptAt) || validAuditDate(country.lastBroadVerifiedAt) ||
     positiveCount(country.discoveryCandidateCount) || hasPublishedRecord(country)) return "in-progress";
  return "untouched";
}

function coverageText(country, status = countryCoverage(country)){
  const label = COVERAGE[status].label;
  const count = orgCount(country);
  const evidence = completionByIso.get(country.iso2);
  if(status === "verified-zero") return label + " · " + evidence.negativeEvidence.checkedAt.slice(0,10);
  if(status === "untouched" || (status === "in-progress" && !count)) return label;
  return label + " · " + count + " nyilvántartott szervezet";
}

async function loadCompletionEvidence(){
  await Promise.all((registry.countries || []).filter(country => COMPLETION_STATES.has(country.researchStatus) &&
    /^[a-z]{2}$/.test(country.iso2) &&
    // The legacy mirror contains records, but has no completion dossier without a recorded broad assessment.
    (country.canonicalDataMode !== "legacy-compatibility-mirror" || validAuditDate(country.lastBroadVerifiedAt))).map(async country => {
    try {
      const response = await fetch("data/countries/"+country.iso2+"/research-completion.json",{
        signal: AbortSignal.timeout?.(5000)
      });
      if(response.ok) completionByIso.set(country.iso2, await response.json());
    } catch (_) { /* Unavailable evidence cannot prove completion or zero. */ }
  }));
}

function typeLabel(item){
  if(item.type === "country" && item.ready === false) return "Ország · kutatás alatt";
  if(item.subtype === "education") return "Oktatás";
  return TYPE_LABELS[item.type] || "Találat";
}

function renderSuggestions(){
  const root = $("#globalSearchSuggestions");
  const input = $("#globalSearch");
  if(!root || !input) return;
  const q = normalize(input.value);
  activeIndex = -1;
  input.removeAttribute("aria-activedescendant");

  if(!q){
    activeSuggestions = [];
    root.hidden = true;
    root.innerHTML = "";
    input.setAttribute("aria-expanded","false");
    return;
  }

  const tokens = q.split(/\s+/).filter(Boolean);
  const score = (item) => {
    const label = normalize(item.label);
    const search = item.search || "";
    let s = 0;
    if(label === q) s += 100;
    if(label.startsWith(q)) s += 60;
    if(label.includes(q)) s += 30;
    if(tokens.every(t => search.includes(t))) s += 20;
    if(!s) return 0;
    if(item.type === "country") s += 6;
    if(item.type === "organization") s += 4;
    if(item.type === "program") s += 5;
    return s;
  };

  activeSuggestions = (searchIndex.items || [])
    .filter(item => item.type !== "program" || eventTime.upcomingEvent(item.startDate ? item : {...item,startDate:item.meta?.split(" · ")[0]}))
    .map(item => ({item, score: score(item)}))
    .filter(x => x.score > 0)
    .sort((a,b) => b.score - a.score || String(a.item.label).localeCompare(String(b.item.label),"hu"))
    .slice(0,12)
    .map(x => x.item);

  if(!activeSuggestions.length){
    root.innerHTML = '<div class="global-search-empty">Nincs elérhető találat a már elkészült országok ellenőrzött adatai között.</div>';
    root.hidden = false;
    input.setAttribute("aria-expanded","true");
    return;
  }

  root.innerHTML = activeSuggestions.map((item,i) => {
    const meta = [typeLabel(item), item.countryLabel, item.city].filter(Boolean).join(" · ");
    return '<button type="button" role="option" id="global-option-'+i+'" aria-selected="false" data-index="'+i+'"><span><strong>'+esc(item.label)+'</strong><small>'+esc(meta)+'</small></span><b>→</b></button>';
  }).join("");
  root.hidden = false;
  input.setAttribute("aria-expanded","true");

  root.querySelectorAll("button").forEach(btn => {
    btn.addEventListener("mousedown", e => e.preventDefault());
    btn.addEventListener("click", () => chooseSuggestion(Number(btn.dataset.index)));
  });
}

function updateActive(){
  const buttons = [...document.querySelectorAll("#globalSearchSuggestions button")];
  buttons.forEach((b,i) => {
    const on = i === activeIndex;
    b.classList.toggle("active",on);
    b.setAttribute("aria-selected",on ? "true":"false");
    if(on){
      $("#globalSearch")?.setAttribute("aria-activedescendant",b.id);
      b.scrollIntoView({block:"nearest"});
    }
  });
}

function chooseSuggestion(index){
  const item = activeSuggestions[index];
  if(!item) return;
  location.href = item.href;
}

function bindSearch(){
  const input = $("#globalSearch");
  if(!input) return;
  input.addEventListener("input", renderSuggestions);
  const close = () => {
    $("#globalSearchSuggestions").hidden = true;
    input.setAttribute("aria-expanded","false");
    input.removeAttribute("aria-activedescendant");
    activeIndex = -1;
  };
  input.addEventListener("keydown", e => {
    if(e.key === "Escape"){close(); return;}
    if(!activeSuggestions.length || $("#globalSearchSuggestions").hidden) return;
    if(e.key === "ArrowDown" || e.key === "ArrowUp"){
      e.preventDefault();
      const last = activeSuggestions.length - 1;
      activeIndex = e.key === "ArrowDown" ? (activeIndex >= last ? 0 : activeIndex + 1) : (activeIndex <= 0 ? last : activeIndex - 1);
      updateActive();
    }else if(e.key === "Enter" && activeIndex >= 0){
      e.preventDefault();
      chooseSuggestion(activeIndex);
    }
  });
  input.addEventListener("blur", () => {
    setTimeout(() => { if(document.activeElement !== input) close(); },120);
  });
  input.addEventListener("focus", () => {
    if(input.value.trim()) renderSuggestions();
  });
}

const coverageFilter = () => $("#worldCoverageFilter")?.value || "";
const coverageMatches = status => !coverageFilter() || coverageFilter() === status;

function renderCountryList(){
  const root = $("#worldCountryList");
  if(!root) return;
  const rows = [...(registry.countries || [])].map(country => ({country, status:countryCoverage(country)}))
    .filter(({status}) => coverageMatches(status))
    .sort((a,b) => countryLabel(a.country).localeCompare(countryLabel(b.country),"hu"));
  const summary = $("#worldCountryCount");
  if(summary) summary.textContent = rows.length + " ország és terület";
  root.innerHTML = rows.length ? rows.map(({country, status}) =>
    '<a href="'+esc(country.route)+'" class="country-'+COVERAGE[status].css+'" data-coverage-status="'+status+'"><strong>'+
    esc(countryLabel(country))+'</strong><span>'+esc(coverageText(country,status))+'</span></a>'
  ).join("") : '<p class="world-country-empty">Ebben az állapotban nincs ország vagy terület.</p>';
}

function addMapCountLabel(doc, el, country, showcase){
  let box;
  try{ box = el.getBBox(); }catch(_){ return null; }
  if(!box || !Number.isFinite(box.x) || !Number.isFinite(box.y)) return null;
  const count = orgCount(country);
  if(!count) return null;
  const ns = "http://www.w3.org/2000/svg";
  const text = doc.createElementNS(ns,"text");
  text.setAttribute("x", String(box.x + box.width/2));
  text.setAttribute("y", String(box.y + box.height/2));
  text.setAttribute("text-anchor","middle");
  text.setAttribute("dominant-baseline","central");
  text.setAttribute("font-family","Arial, sans-serif");
  text.setAttribute("font-weight","800");
  text.setAttribute("font-size", box.width < 8 || box.height < 8 ? "4.2" : "6.2");
  text.setAttribute("fill", "#183F35");
  text.setAttribute("stroke","#F5F2EA");
  text.setAttribute("stroke-width","2");
  text.setAttribute("paint-order","stroke");
  text.setAttribute("pointer-events","none");
  text.setAttribute("aria-hidden","true");
  text.textContent = String(count);
  const layer = el.parentNode || doc.documentElement;
  if (!showcase) {
    layer.appendChild(text);
    return text;
  }
  const badge = doc.createElementNS(ns,"g");
  badge.setAttribute("pointer-events","none");
  badge.setAttribute("aria-hidden","true");
  badge.dataset.showcaseBadge = country.iso2;
  const background = doc.createElementNS(ns,"rect");
  const width = String(count).length * 5 + 6;
  background.setAttribute("x",String(box.x + (box.width - width)/2));
  background.setAttribute("y",String(box.y + box.height/2 - 5.5));
  background.setAttribute("width",String(width));
  background.setAttribute("height","11");
  background.setAttribute("rx","5.5");
  background.setAttribute("fill","#23533F");
  background.setAttribute("stroke","#F5F2EA");
  background.setAttribute("stroke-width","1.4");
  text.setAttribute("font-size","7.5");
  text.setAttribute("fill","#FFFFFF");
  text.setAttribute("stroke","none");
  badge.append(background,text);
  layer.appendChild(badge);
  return badge;
}

function bindWorldMap(){
  const obj = $("#worldMap");
  const viewport = $("#worldMapViewport");
  if(!obj || !viewport || obj.dataset.dorappBound) return;
  obj.dataset.dorappBound="true";
  const featuredCountries = new Set((obj.dataset.mapFeaturedCountries || "").split(/\s+/).filter(Boolean));

  let scale = 1;
  let x = 0;
  let y = 0;
  let dragging = false;
  let pointerX = 0;
  let pointerY = 0;
  let startX = 0;
  let startY = 0;
  const minScale = 1;
  const maxScale = 6;

  const shell = obj.closest(".world-map-shell");
  const toolbar = shell?.querySelector(".world-map-toolbar");
  if(shell && toolbar && !toolbar.querySelector("[data-map-fullscreen]")){
    const fullscreen=document.createElement("button");
    fullscreen.type="button";
    fullscreen.dataset.mapFullscreen="";
    fullscreen.textContent="⛶";
    fullscreen.title="Térkép teljes képernyőn";
    fullscreen.setAttribute("aria-label","Térkép teljes képernyőn");
    const syncFullscreen=()=>{
      const active=document.fullscreenElement===shell||shell.classList.contains("map-fullscreen-fallback");
      fullscreen.textContent=active?"×":"⛶";
      fullscreen.title=active?"Teljes képernyő bezárása":"Térkép teljes képernyőn";
      fullscreen.setAttribute("aria-label",fullscreen.title);
      document.body.classList.toggle("map-fullscreen-open",active);
    };
    fullscreen.addEventListener("click",async()=>{
      const active=document.fullscreenElement===shell||shell.classList.contains("map-fullscreen-fallback");
      if(active){
        if(document.fullscreenElement) await document.exitFullscreen?.();
        shell.classList.remove("map-fullscreen-fallback");
      }else if(shell.requestFullscreen){
        try{await shell.requestFullscreen();}catch(_){shell.classList.add("map-fullscreen-fallback");}
      }else shell.classList.add("map-fullscreen-fallback");
      syncFullscreen();
      applyTransform();
    });
    document.addEventListener("fullscreenchange",()=>{syncFullscreen();applyTransform();});
    toolbar.appendChild(fullscreen);
  }

  const clampPan = () => {
    if(scale <= 1){ x = 0; y = 0; return; }
    const rect = viewport.getBoundingClientRect();
    const maxX = rect.width * (scale - 1) / 2;
    const maxY = rect.height * (scale - 1) / 2;
    x = Math.max(-maxX, Math.min(maxX, x));
    y = Math.max(-maxY, Math.min(maxY, y));
  };
  const applyTransform = () => {
    clampPan();
    obj.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`;
    const surface=obj.contentDocument?.documentElement;
    if(surface) surface.style.touchAction=scale>1?"none":"pan-y";
    viewport.classList.toggle("is-zoomed", scale > 1);
    const z = $("#worldMapZoomValue");
    if(z) z.textContent = Math.round(scale*100)+"%";
  };
  const setScale = (next) => {
    scale = Math.max(minScale,Math.min(maxScale,next));
    applyTransform();
  };
  $("#worldMapZoomIn")?.addEventListener("click",()=>setScale(scale*1.45));
  $("#worldMapZoomOut")?.addEventListener("click",()=>setScale(scale/1.45));
  $("#worldMapZoomReset")?.addEventListener("click",()=>{scale=1;x=0;y=0;applyTransform();});
  viewport.addEventListener("wheel",e=>{
    e.preventDefault();
    setScale(scale*(e.deltaY<0?1.18:1/1.18));
  },{passive:false});
  viewport.addEventListener("pointerdown",e=>{
    if(scale<=1) return;
    dragging=true;pointerX=e.clientX;pointerY=e.clientY;startX=x;startY=y;
    viewport.setPointerCapture?.(e.pointerId);
    viewport.classList.add("is-dragging");
  });
  viewport.addEventListener("pointermove",e=>{
    if(!dragging) return;
    x=startX+(e.clientX-pointerX);y=startY+(e.clientY-pointerY);applyTransform();
  });
  const endDrag=e=>{
    dragging=false;viewport.classList.remove("is-dragging");
    try{viewport.releasePointerCapture?.(e.pointerId)}catch(_){}
  };
  viewport.addEventListener("pointerup",endDrag);
  viewport.addEventListener("pointercancel",endDrag);

  let pinchDistance = 0;
  viewport.addEventListener("touchstart",e=>{
    if(e.touches.length===2){
      pinchDistance=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    }
  },{passive:true});
  viewport.addEventListener("touchmove",e=>{
    if(e.touches.length!==2 || !pinchDistance) return;
    const d=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    setScale(scale*(d/pinchDistance));pinchDistance=d;
  },{passive:true});
  viewport.addEventListener("touchend",()=>{pinchDistance=0},{passive:true});

  const bindEmbeddedPan = surface => {
    if(!surface || surface.dataset.dorappPanBound) return;
    surface.dataset.dorappPanBound="true";
    surface.style.touchAction=scale>1?"none":"pan-y";
    surface.style.userSelect="none";
    const pointers=new Map();
    let dragStart=null;
    let pinchStart=null;
    let moved=false;
    const point=e=>({x:e.clientX,y:e.clientY});
    surface.addEventListener("pointerdown",e=>{
      pointers.set(e.pointerId,point(e));
      moved=false;
      if(pointers.size===1 && scale>1){
        dragStart={px:e.clientX,py:e.clientY,x,y};
        viewport.classList.add("is-dragging");
      }else if(pointers.size===2){
        const p=[...pointers.values()];
        pinchStart={distance:Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y),scale};
        dragStart=null;
        viewport.classList.add("is-dragging");
      }
    });
    surface.addEventListener("pointermove",e=>{
      if(!pointers.has(e.pointerId)) return;
      pointers.set(e.pointerId,point(e));
      if(pointers.size===2 && pinchStart?.distance){
        const p=[...pointers.values()];
        const distance=Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y);
        setScale(pinchStart.scale*distance/pinchStart.distance);
        moved=true;
        e.preventDefault();
      }else if(dragStart && scale>1){
        const dx=e.clientX-dragStart.px;
        const dy=e.clientY-dragStart.py;
        if(!moved && Math.abs(dx)+Math.abs(dy)<=4) return;
        if(!moved){
          moved = true;
          try{surface.setPointerCapture(e.pointerId);}catch(_){}
        }
        x=dragStart.x+dx;
        y=dragStart.y+dy;
        applyTransform();
        e.preventDefault();
      }
    },{passive:false});
    const end=e=>{
      pointers.delete(e.pointerId);
      try{surface.releasePointerCapture(e.pointerId);}catch(_){}
      if(pointers.size<2) pinchStart=null;
      if(!pointers.size){dragStart=null;viewport.classList.remove("is-dragging");}
    };
    surface.addEventListener("pointerup",end);
    surface.addEventListener("pointercancel",end);
    surface.addEventListener("click",e=>{if(moved){e.preventDefault();e.stopPropagation();moved=false;}},true);
    surface.addEventListener("wheel",e=>{e.preventDefault();setScale(scale*(e.deltaY<0?1.18:1/1.18));},{passive:false});
  };

  let decoratedDocument;
  let mapRows = [];
  let mapFailed = false;
  const statusEl = $("#worldMapStatus");
  const defaultMapStatus = statusEl?.textContent || "";
  const mapCoverage = $("#worldMapCoverage");

  const refreshFilter = () => {
    const isFiltered = !!coverageFilter();
    let mappedCount = 0;
    for(const row of mapRows){
      const on = coverageMatches(row.status);
      mappedCount += Number(on);
      row.el.setAttribute("tabindex",on ? "0" : "-1");
      row.el.style.pointerEvents = on ? "" : "none";
      row.el.style.opacity = on ? "" : ".22";
      if(on) row.el.removeAttribute("aria-hidden");
      else row.el.setAttribute("aria-hidden","true");
      if(row.countLabel) row.countLabel.style.display = on ? "" : "none";
    }
    const matched = (registry.countries || []).filter(country => coverageMatches(countryCoverage(country))).length;
    const fallbackCount = matched - mappedCount;
    if(mapCoverage){
      mapCoverage.textContent = mapFailed ? "A térkép nem tölthető be. Az országlista továbbra is használható." :
        (isFiltered ? mappedCount+" találat a térképen. " : "") +
        (fallbackCount > 0 ? fallbackCount+" ország és terület a teljes listából választható ki." : "");
    }
    if(statusEl) statusEl.textContent = mapFailed ? "Válassz országot a listából." : defaultMapStatus;
    if($(".country-directory")?.open) renderCountryList();
  };

  const paint = (el, fill) => {
    if(el.matches?.("path,polygon,rect,circle,ellipse")) el.style.fill = fill;
    el.querySelectorAll?.("path,polygon,rect,circle,ellipse").forEach(n => n.style.fill = fill);
  };

  const decorateMap = () => {
    const doc = obj.contentDocument;
    if(!doc || doc === decoratedDocument || doc.documentElement?.localName !== "svg") return;
    decoratedDocument = doc;
    mapFailed = false;
    bindEmbeddedPan(doc.documentElement);
    const byIso = new Map((registry.countries || []).map(c => [String(c.iso2||"").toLowerCase(),c]));
    const processed = new Set();
    const ns = "http://www.w3.org/2000/svg";
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    doc.documentElement.style.background = "#F5F2EA";
    doc.querySelectorAll("path,polygon,rect,circle,ellipse").forEach(el => {
      // Geography without a corresponding registry record is not a research claim.
      el.style.fill = "#E8E5DC";
      el.style.stroke = "#F5F2EA";
      el.style.strokeWidth = ".65";
      el.style.transition = reducedMotion ? "none" : "fill .14s ease";
    });
    mapRows = [];
    doc.querySelectorAll("[id]").forEach(el => {
      const iso = String(el.id||"").toLowerCase();
      const country = byIso.get(iso);
      if(!country || processed.has(iso)) return;
      processed.add(iso);
      const status = countryCoverage(country);
      // Showcase styling does not change the actual research status or filtering.
      const showcase = featuredCountries.has(iso) && hasPublishedRecord(country);
      const featured = status === "in-progress" && showcase;
      const presentation = showcase ? SHOWCASE_PAINT : COVERAGE[status];
      const label = countryLabel(country)+" · "+coverageText(country,status)+(featured ? " · Bemutatópélda" : "");
      paint(el,presentation.fill);
      el.style.stroke = presentation.fill === "#DDDCD5" ? "#9B9B91" : "#F5F2EA";
      el.style.strokeWidth = presentation.fill === "#DDDCD5" ? "1.1" : ".65";
      const title = doc.createElementNS(ns,"title");
      title.textContent = label;
      el.prepend(title);
      el.dataset.coverageStatus = status;
      if(featured) el.dataset.mapFeatured = "true";
      if(showcase) el.dataset.mapShowcase = "true";
      el.setAttribute("aria-label",label);
      el.setAttribute("role","link");
      el.style.cursor = "pointer";
      let hovering = false;
      let focused = false;
      const draw = () => {
        paint(el,hovering || focused ? presentation.hover : presentation.fill);
        el.style.outline = focused ? "2px solid #18382f" : "";
        if(statusEl && (hovering || focused)) statusEl.textContent = label;
      };
      el.addEventListener("mouseenter",() => {hovering = true; draw();});
      el.addEventListener("mouseleave",() => {hovering = false; draw();});
      el.addEventListener("focus",() => {focused = true; draw();});
      el.addEventListener("blur",() => {focused = false; draw();});
      const go = () => {if(coverageMatches(status)) location.href = country.route;};
      el.addEventListener("click",go);
      el.addEventListener("keydown",e => {
        if(e.key === "Enter" || e.key === " "){e.preventDefault();go();}
      });
      mapRows.push({el, status, countLabel:addMapCountLabel(doc,el,country,showcase)});
    });
    refreshFilter();
  };
  $("#worldCoverageFilter")?.removeAttribute("disabled");
  $("#worldCoverageFilter")?.addEventListener("change", () => {
    const directory = $(".country-directory");
    if(directory) directory.open = true;
    refreshFilter();
  });
  const mapUnavailable = () => {mapFailed = true; refreshFilter();};
  obj.addEventListener("error",mapUnavailable);
  obj.addEventListener("load", decorateMap);
  if(obj.contentDocument?.readyState === "complete") decorateMap();
  window.setTimeout(() => {if(!decoratedDocument) mapUnavailable();},5000);
  applyTransform();
}

function populateCalendarCountries(){
  const select = $("#globalCalendarCountry");
  if(!select) return;
  const countries = [...new Map((globalEvents.events||[]).filter(e=>eventTime.upcomingEvent(e)).map(e => [e.country,e.countryLabel])).entries()]
    .sort((a,b) => String(a[1]).localeCompare(String(b[1]),"hu"));
  select.innerHTML = '<option value="">Minden ország</option>' + countries.map(([iso,label]) => '<option value="'+esc(iso)+'">'+esc(label)+'</option>').join("");
}

let calendarMonth, calendarMonthLoading;
function renderGlobalCalendar(ready = true){
  const root = $("#globalCalendarGrid");
  const countEl = $("#globalCalendarCount");
  const empty = $("#globalCalendarEmpty");
  if(!root) return;
  const country = $("#globalCalendarCountry")?.value || "";
  const q = normalize($("#globalCalendarSearch")?.value || "");
  const rows = (globalEvents.events || []).filter(e => {
    if(!eventTime.upcomingEvent(e)) return false;
    if(country && e.country !== country) return false;
    if(!q) return true;
    return normalize([e.name,e.countryLabel,e.city,e.region,e.venue,e.organizer,(e.categories||[]).join(" ")].filter(Boolean).join(" ")).includes(q);
  });
  if(ready && !calendarMonthLoading) {
    calendarMonthLoading=import("./event-month.mjs?v=1").then(({mountEventMonth})=>{
      calendarMonth=mountEventMonth(root,()=>renderGlobalCalendar());
      if(calendarPromise) renderGlobalCalendar();
    }).catch(()=>{});
  }
  const visibleRows=calendarMonth?.select(rows,{available:ready}) || rows;
  if(countEl) countEl.textContent = rows.length+" közelgő program";
  if(empty) empty.hidden = !!rows.length || !!calendarMonth?.active();
  root.innerHTML = visibleRows.map(e => '<article class="global-event-card"><div class="global-event-meta">'+esc(e.countryLabel)+' · '+esc(eventTime.localEventRange(e))+'</div><h3>'+esc(e.name)+'</h3><p>'+esc([e.city,e.venue,e.organizer].filter(Boolean).join(" · "))+'</p><a href="'+esc(e.href)+'">Program részletei →</a></article>').join("");
}

function bindCalendar(){
  void import("./autocomplete.mjs?v=2").then(({attachSuggestions})=>
    attachSuggestions($("#globalCalendarSearch"),async()=>{
      await ensureCalendar();
      const iso=$("#globalCalendarCountry")?.value;
      return (globalEvents.events||[]).filter(row=>(!iso||row.country===iso)&&eventTime.upcomingEvent(row))
        .flatMap(row=>[row.name,row.city,row.venue,row.organizer,...(row.categories||[])]);
    })).catch(()=>{});
  $("#globalCalendarCountry")?.addEventListener("change",()=>{void ensureCalendar().then(()=>{if(calendarPromise)renderGlobalCalendar();});});
  $("#globalCalendarSearch")?.addEventListener("input",()=>{void ensureCalendar().then(()=>{if(calendarPromise)renderGlobalCalendar();});});
}

function organizationItems(){
  return (searchIndex.items || []).filter(item => item.type === "organization");
}

function organizationType(item){
  return item.category || item.entityType || (item.subtype === "education" ? "Oktatás" : "Szervezet");
}

function shortCountryLabel(item){
  return item.country === "us" ? "USA" : item.countryLabel;
}

function populateOrganizationFilters(){
  const rows = organizationItems();
  const countrySelect = $("#organizationCountry");
  const typeSelect = $("#organizationType");
  if(countrySelect){
    const countries = [...new Map(rows.map(item => [item.country,item.countryLabel])).entries()]
      .sort((a,b) => String(a[1]).localeCompare(String(b[1]),"hu"));
    countrySelect.innerHTML = '<option value="">Minden ország</option>' + countries.map(([iso,label]) => '<option value="'+esc(iso)+'">'+esc(label)+'</option>').join("");
  }
  if(typeSelect){
    const types = [...new Set(rows.map(organizationType).filter(Boolean))].sort((a,b) => a.localeCompare(b,"hu"));
    typeSelect.innerHTML = '<option value="">Minden típus</option>' + types.map(type => '<option value="'+esc(type)+'">'+esc(type)+'</option>').join("");
  }
}

function renderOrganizations(resetLimit = false){
  const root = $("#organizationDirectory");
  if(!root) return;
  if(resetLimit) organizationLimit = 24;
  const country = $("#organizationCountry")?.value || "";
  const type = $("#organizationType")?.value || "";
  const tokens = normalize($("#organizationSearch")?.value || "").split(/\s+/).filter(Boolean);
  const rows = organizationItems().filter(item => {
    if(country && item.country !== country) return false;
    if(type && organizationType(item) !== type) return false;
    const search = normalize(item.search || item.label || "");
    return tokens.every(token => search.includes(token));
  }).sort((a,b) => String(a.label).localeCompare(String(b.label),"hu"));
  const visible = rows.slice(0,organizationLimit);
  const count = $("#organizationCount");
  const empty = $("#organizationEmpty");
  const more = $("#organizationMore");
  if(count) count.textContent = rows.length+" ellenőrzött találat";
  if(empty) empty.hidden = !!rows.length;
  if(more){
    more.hidden = visible.length >= rows.length;
    more.textContent = "További szervezetek ("+(rows.length-visible.length)+")";
  }
  root.innerHTML = visible.map(item => {
    const meta = [shortCountryLabel(item),item.city,organizationType(item)].filter(Boolean).join(" · ");
    return '<article class="global-organization-row"><div class="global-organization-copy"><div class="global-organization-meta">'+esc(meta)+'</div><h3><a href="'+esc(item.href)+'">'+esc(item.label)+'</a></h3>'+(item.summary?'<p>'+esc(item.summary)+'</p>':'')+'</div><a class="global-organization-link" href="'+esc(item.href)+'" aria-label="Adatlap – '+esc(item.label)+'">Adatlap <span aria-hidden="true">→</span></a></article>';
  }).join("");
}

function bindOrganizationDirectory(){
  void import("./autocomplete.mjs?v=2").then(({attachSuggestions})=>
    attachSuggestions($("#organizationSearch"),async()=>{
      await ensureSearchIndex();
      const iso=$("#organizationCountry")?.value,type=$("#organizationType")?.value;
      return organizationItems().filter(row=>(!iso||row.country===iso)&&(!type||organizationType(row)===type))
        .flatMap(row=>[row.label,row.city,...(row.categories||[])]);
    })).catch(()=>{});
  $("#organizationCountry")?.addEventListener("change",()=>renderOrganizations(true));
  $("#organizationType")?.addEventListener("change",()=>renderOrganizations(true));
  $("#organizationSearch")?.addEventListener("input",()=>renderOrganizations(true));
  $("#organizationMore")?.addEventListener("click",()=>{organizationLimit += 24;renderOrganizations();});
  $("#organizationReset")?.addEventListener("click",()=>{
    if($("#organizationCountry")) $("#organizationCountry").value = "";
    if($("#organizationType")) $("#organizationType").value = "";
    if($("#organizationSearch")) $("#organizationSearch").value = "";
    renderOrganizations(true);
  });
}

let searchIndexPromise = null;
let calendarPromise = null;
let searchIndexLoaded = false;

function ensureSearchIndex(){
  if(!searchIndexPromise){
    const main = fetch("data/global-search-index.json",{cache:"no-store"})
      .then(r=>{if(!r.ok)throw new Error("search-index-unavailable");return r.json();});
    const encyclopedia = fetch("data/encyclopedia.json")
      .then(r=>r.ok ? r.json() : null).catch(()=>null);
    searchIndexPromise = Promise.all([main, encyclopedia])
      .then(([data, wiki])=>{
        const labels = new Map((registry.countries || []).map(c=>[c.iso2, countryLabel(c)]));
        for(const item of data.items || []){
          const row = item.type === "organization" && item.subtype !== "education" && wiki?.organizations?.[item.country + "/" + item.id];
          if(row){
            const titles = (row.wikipedia || []).map(url=>{
              try{return decodeURIComponent(new URL(url).pathname.split("/wiki/")[1] || "").replaceAll("_"," ");}
              catch{return "";}
            });
            item.search = normalize([item.search, ...(row.aliases || []), ...titles, "Wikipédia"].join(" "));
          }
        }
        for(const person of wiki?.people || []){
          if(!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(person.id) || !person.name) continue;
          const places = (person.countries || []).map(c=>labels.get(c) || c.toUpperCase()).join(", ");
          const status = person.status === "deceased" ? "elhunyt" : "élő";
          data.items.push({type:"person", label:person.name, countryLabel:places, href:"wikipedia/#"+person.id,
            search:normalize([person.name, ...(person.aliases || []), places, person.connection, status, "Wikipédia"].join(" "))});
        }
        searchIndex = data;
        searchIndexLoaded = true;
        $("#organizationCount")?.removeAttribute("role");
        populateOrganizationFilters();
        renderOrganizations();
        if($("#globalSearch")?.value.trim()) renderSuggestions();
        return data;
      })
      .catch(()=>{
        searchIndexPromise = null; // Permit a subsequent focus/input to retry.
        searchIndexLoaded = false;
        searchIndex = {items:[]};
        populateOrganizationFilters();
        renderOrganizations();
        const count = $("#organizationCount");
        if(count){
          count.textContent = "A szervezetadatok nem tölthetők be. Próbáld újra a keresőmezőre kattintva.";
          count.setAttribute("role","alert");
        }
        const empty = $("#organizationEmpty");
        if(empty) empty.hidden = true;
        const suggestions = $("#globalSearchSuggestions");
        if(suggestions && $("#globalSearch")?.value.trim()){
          suggestions.innerHTML = '<div class="global-search-empty" role="status">A kereső átmenetileg nem érhető el. Próbáld újra.</div>';
          suggestions.hidden = false;
        }
        return searchIndex;
      });
  }
  return searchIndexPromise;
}

function ensureCalendar(){
  if(!calendarPromise){
    calendarPromise = fetch("data/global-events.json",{cache:"no-store"})
      .then(r=>{if(!r.ok)throw new Error("calendar-unavailable");return r.json();})
      .then(data=>{
        globalEvents = data;
        $("#globalCalendarCount")?.removeAttribute("role");
        populateCalendarCountries();
        renderGlobalCalendar();
        return data;
      })
      .catch(()=>{
        calendarPromise = null; // Retry on next calendar interaction.
        globalEvents={events:[]};
        populateCalendarCountries();
        renderGlobalCalendar(false);
        const count = $("#globalCalendarCount");
        if(count){
          count.textContent = "A programnaptár nem tölthető be. Próbáld újra a szűrő használatával.";
          count.setAttribute("role","alert");
        }
        const empty = $("#globalCalendarEmpty");
        if(empty) empty.hidden = true;
        return globalEvents;
      });
  }
  return calendarPromise;
}

function loadWhenNear(selector,load){
  const target=$(selector);
  if(!target)return;
  if(!("IntersectionObserver" in window)){
    load();
    return;
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(entry=>entry.isIntersecting)){
      observer.disconnect();
      load();
    }
  },{rootMargin:"48px 0px"});
  observer.observe(target);
}

function armAtlasOpening(map){
  const viewport=map.closest(".world-map-viewport");
  if(!viewport || !("IntersectionObserver" in window) || !matchMedia("(prefers-reduced-motion: no-preference)").matches)return;
  map.addEventListener("load",()=>{
    if(!map.contentDocument?.querySelector("svg"))return;
    const observer=new IntersectionObserver(entries=>{
      if(!entries.some(entry=>entry.isIntersecting))return;
      observer.disconnect();
      viewport.classList.add("atlas-opening-visible");
    },{threshold:.25});
    observer.observe(viewport);
  },{once:true});
}

function setupAtlasViews(){
  const atlas=$("#atlasBrowse");
  const buttons=[...document.querySelectorAll("[data-atlas-view]")];
  const mobile=matchMedia("(max-width:760px)");
  let ready=false, activated=false, observed=false;
  const activate=(immediate=false)=>{
    if(!ready || activated || (atlas?.tagName==="DETAILS" && !atlas.open) || atlas?.dataset.atlasLayout==="list")return;
    const map=$("#worldMap");
    if(!map)return;
    if(mobile.matches && !immediate && "IntersectionObserver" in window){
      if(!observed){
        observed=true;
        const observer=new IntersectionObserver(entries=>{
          if(!entries.some(entry=>entry.isIntersecting)) return;
          observer.disconnect();
          observed=false;
          activate(true);
        },{rootMargin:"80px 0px"});
        observer.observe(map);
      }
      return;
    }
    activated=true;
    // Bind before assigning the URL so a cached SVG cannot outrun its load listener.
    bindWorldMap();
    armAtlasOpening(map);
    if(map.dataset.mapSrc && !map.hasAttribute("data"))map.setAttribute("data",map.dataset.mapSrc);
  };
  const select=(view,manual=false)=>{
    if(!atlas || !buttons.length)return;
    // The full country list must not retain a filter whose control is hidden with the map.
    const filter=$("#worldCoverageFilter");
    if(view==="list" && filter?.value){
      filter.value="";
      filter.dispatchEvent(new Event("change",{bubbles:true}));
    }
    if(view==="list" && $(".world-map-shell")?.contains(document.activeElement)){
      buttons.find(button=>button.dataset.atlasView==="list")?.focus();
    }
    atlas.dataset.atlasLayout=view;
    buttons.forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.atlasView===view)));
    activate(manual===true);
  };
  if(buttons.length){
    $(".atlas-view-switch").hidden=false;
    buttons.forEach(button=>button.addEventListener("click",()=>select(button.dataset.atlasView,true)));
    select("map");
  }
  atlas?.addEventListener("toggle",()=>activate());
  return ()=>{ready=true;activate();};
}

async function init(){
  eventTime = await import("./event-time.mjs?v=20261217-range");
  const legacyHashRoutes = {
    "#naptar":"countries/at/#programok",
    "#oktatas":"countries/at/#oktatas",
    "#terkep":"countries/at/#terkep"
  };
  if(legacyHashRoutes[location.hash]){
    location.replace(legacyHashRoutes[location.hash]);
    return;
  }

  bindSearch();
  bindOrganizationDirectory();
  bindCalendar();

  const globalSearch = $("#globalSearch");
  const countryDirectory=$(".country-directory");
  const atlasSearchVisible=()=>!globalSearch?.closest("details") || countryDirectory?.open;
  globalSearch?.addEventListener("focus",()=>{void ensureSearchIndex();});
  globalSearch?.addEventListener("input",()=>{void ensureSearchIndex();});
  // A fast keystroke or an autofocus action can precede this deferred initialization.
  if(globalSearch && atlasSearchVisible() && (globalSearch.value.trim() || document.activeElement === globalSearch)){
    void ensureSearchIndex();
  }
  document.querySelectorAll("[data-open-country-list]").forEach(button=>button.addEventListener("click",()=>{
    if(!countryDirectory)return;
    countryDirectory.open=true;
    if(registry.countries.length && !$("#worldCountryList a"))renderCountryList();
    countryDirectory.querySelector("summary")?.focus();
    countryDirectory.scrollIntoView({block:"nearest"});
  }));
  const initialQuery=new URLSearchParams(location.search).get("q");
  if(initialQuery && globalSearch){
    globalSearch.value=initialQuery.trim().slice(0,160);
    const loadLegacyQuery=()=>{
      if(!atlasSearchVisible())return;
      countryDirectory?.removeEventListener("toggle",loadLegacyQuery);
      void ensureSearchIndex();
    };
    if(atlasSearchVisible())loadLegacyQuery();
    else countryDirectory?.addEventListener("toggle",loadLegacyQuery);
  }
  for(const id of ["#organizationCountry","#organizationType","#organizationSearch"]){
    $(id)?.addEventListener("focus",()=>{void ensureSearchIndex();});
    $(id)?.addEventListener("input",()=>{void ensureSearchIndex();});
    $(id)?.addEventListener("change",()=>{void ensureSearchIndex();});
  }
  $("#globalCalendarSearch")?.addEventListener("focus",()=>{void ensureCalendar();});
  $("#globalCalendarCountry")?.addEventListener("focus",()=>{void ensureCalendar();});

  let g;
  try {
    g=await fetch("data/global.json",{cache:"no-store"}).then(r=>{
      if(!r.ok)throw new Error("global-registry-unavailable");
      return r.json();
    });
    if(!Array.isArray(g?.countries) || !g.countries.length) throw new Error("global-registry-invalid");
  } catch (_) {
    const status=$("#worldMapStatus");
    if(status){
      status.textContent="Az országadatok átmenetileg nem érhetők el. Frissítsd az oldalt a próbálkozáshoz.";
      status.setAttribute("role","alert");
    }
    $("#worldMapViewport")?.setAttribute("hidden","");
    $(".world-map-toolbar")?.setAttribute("hidden","");
    $("[data-open-country-list]")?.setAttribute("hidden","");
    $("#worldCoverageFilter")?.setAttribute("disabled","");
    const directory = $(".country-directory");
    if(directory) directory.open = true;
    const list = $("#worldCountryList");
    if(list) list.textContent = "Az országlista átmenetileg nem érhető el.";
    return;
  }
  registry=g;
  window.dispatchEvent(new CustomEvent("dorapp:registry",{detail:g.countries}));
  await loadCompletionEvidence();
  const showCountryList=()=>{
    if(!countryDirectory?.open) return;
    renderCountryList();
    countryDirectory.removeEventListener("toggle",showCountryList);
  };
  if(countryDirectory?.open) showCountryList();
  else countryDirectory?.addEventListener("toggle",showCountryList);
  activateAtlas();
  // The full directories load only near usable filters or on focus/input.
  loadWhenNear(".global-organization-filters",()=>{void ensureSearchIndex();});
  loadWhenNear(".global-calendar-filters",()=>{void ensureCalendar();});
}

// Keep the map selected at every width; on mobile load the SVG near the viewport.
const activateAtlas=setupAtlasViews();
requestAnimationFrame(()=>requestAnimationFrame(init));

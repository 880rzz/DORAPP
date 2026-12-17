(() => {
  const root = document.body;
  const iso = (root.dataset.country || "").toLowerCase();
  if (!iso) return;

  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m]));
  const norm = (v) => String(v ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("hu").trim();
  const collator = new Intl.Collator("hu",{sensitivity:"base"});
  const uniq = (a) => [...new Set(a.filter(Boolean).map(x=>String(x).trim()).filter(Boolean))].sort(collator.compare);

  let eventTime;
  let finishCountryMapSelection = async () => {};
  let orgs=[], education=[], events=[], activeRegion="";
  let regionNames={}, orgById=new Map(), eventById=new Map();

  const regionOf = (x) => String(x?.region || x?.state || (x?.scope==="national" ? "Országos" : "") || "Régió nélkül");
  const regionLabel = (x) => regionNames[x] || x;
  const regionalRecordLabel = (["at","nl","us"].includes(iso)) ? "nyilvántartott közösségi vagy intézményi adatlap" : "ellenőrzött magyar szervezet";

  function activitiesOf(o){
    return [...(o.activities||[]), ...(o.categories||[]), ...(o.activityCategories||[])].filter(Boolean);
  }
  // Aliases are country-scoped; don't infer a place from a description.
  // Official English name: https://www.denhaag.nl/en/
  // Hungarian name: https://haga.mfa.gov.hu/
  const nlCityNames = new Map([["haga","Den Haag"],["the hague","Den Haag"],["den haag","Den Haag"]]);
  const cityAliases = iso === "at" ? { "bécs":"Wien", "becs":"Wien", "vienna":"Wien", "wien":"Wien" } : {};
  const wordFold = value => norm(value).replace(/\s+/g," ");
  function cityLabel(value){
    const key=wordFold(value);
    if(iso==="nl") return nlCityNames.get(key) || value;
    return Object.hasOwn(cityAliases,key) ? cityAliases[key] : value;
  }
  // Verified self-name: https://www.hunyouth.org/netherlands
  const nlOrgAliases = new Map([["hya-netherlands",["HYA","HYA Netherlands"]]]);
  const nlOrgLabels = new Map([...nlOrgAliases].flatMap(([id,labels])=>labels.map(label=>[wordFold(label),id])));
  const nonCities = new Set(["online", "orszagos", "national", ...(iso==="at" ? ["burgenland","also-ausztria"] : [])]);
  function cityNames(x){
    return uniq([x?.city,...(x?.serviceLocations||[]).map(l=>l?.city)].flatMap(value =>
      String(value||"").split(/\s+\/\s+/).map(part=>part.split(/\s+[–—]\s+/)[0].trim())
    ).filter(part=>!nonCities.has(norm(part))).map(cityLabel));
  }
  const inCity = (row,city) => !city || cityNames(row).some(x=>norm(x)===norm(cityLabel(city)));
  const eventOrgIds = e => [e?.organizerId,e?.organizationId].filter(Boolean);
  function providerRows(ids){
    return ids.map(id=>orgById.get(id)).filter(Boolean);
  }
  const contactFields = o => [o?.contactName,o?.email,o?.phone,o?.contactUrl,o?.contact?.email,o?.contact?.phone,o?.contact?.url];
  function matchesContact(query,rows){
    if(!query) return true;
    const digits=value=>String(value||"").replace(/\D/g,"");
    const isPhone=/^[+()0-9. /-]+$/.test(query) && digits(query).length>=4;
    return rows.some(row=>contactFields(row).some(value=>value && (isPhone ? digits(value).includes(digits(query)) : norm(value).includes(query))));
  }
  function matchesActivity(value,rows){
    return !value || rows.some(row=>activitiesOf(row).some(a=>norm(a)===norm(value)));
  }
  function queryToken(token){
    return Object.hasOwn(cityAliases,token) ? norm(cityAliases[token]) : token;
  }
  function socialLinks(o){
    const rows = [];
    if(o.website) rows.push(["Weboldal",o.website]);
    if(o.facebook) rows.push(["Facebook",o.facebook]);
    if(o.instagram) rows.push(["Instagram",o.instagram]);
    if(o.youtube) rows.push(["YouTube",o.youtube]);
    if(o.linkedin) rows.push(["LinkedIn",o.linkedin]);
    for(const c of (o.publicChannels||[])){
      if(c?.url && !rows.some(x=>x[1]===c.url)) rows.push([c.label||c.platform||"Közösségi oldal",c.url]);
    }
    return rows;
  }
  function calendarSummary(o){
    const sources=(o.calendarSources||[]).filter(x=>x?.url);
    if(!sources.length) return "";
    const ingest=sources.filter(x=>x.ingestEvents).length;
    return ingest ? `${sources.length} programforrás · ${ingest} automatikus` : `${sources.length} programforrás`;
  }

  function card(o){
    const region=regionLabel(regionOf(o));
    const socials=socialLinks(o).slice(0,3).map(([l,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener external">${esc(l)}</a>`).join("");
    const cal=calendarSummary(o);
    return `<article class="card country-org-card" data-org-id="${esc(o.id)}" data-region="${esc(regionOf(o))}">
      <div class="meta">${esc(region)} · ${esc(o.city||"országos")} · ${esc(o.type||"szervezet")}</div>
      <h3>${esc(o.name)}</h3>
      <p>${esc(o.summary||o.intro||"Ellenőrzött magyar diaszpóra-szervezet.")}</p>
      ${cal?`<p class="site-status"><strong>Programok:</strong> ${esc(cal)}</p>`:""}
      <div class="links"><a href="organizations/${encodeURIComponent(o.id)}.html">Teljes adatlap →</a>${socials}</div>
    </article>`;
  }

  function buildOptions(){
    const regionSel=$("#countryRegion"), citySel=$("#countryCity"), orgSel=$("#countryOrganization"), actSel=$("#countryActivity"), progSel=$("#countryProgram");
    const priorSelections = [citySel, orgSel, actSel, progSel].map(el => [el, el?.value || ""]);
    const currentRegion=regionSel?.value||"";
    const regions=uniq([...Object.keys(regionNames),...orgs.map(regionOf),...education.map(regionOf),...events.map(regionOf)].filter(x=>x&&x!=="Régió nélkül"));
    if(regionSel) regionSel.innerHTML='<option value="">Minden tartomány / régió</option>'+regions.map(x=>`<option value="${esc(x)}">${esc(regionLabel(x))}</option>`).join("");
    if(regionSel && regions.includes(currentRegion)) regionSel.value=currentRegion;

    const chosenRegion=regionSel?.value||activeRegion||"";
    const scope = x => !chosenRegion || regionOf(x)===chosenRegion;
    const cities=uniq([...orgs.filter(x=>x.entityClass!=="activity"),...education,...events].filter(scope).flatMap(cityNames));
    if(citySel) citySel.innerHTML='<option value="">Minden város</option>'+cities.map(x=>`<option>${esc(x)}</option>`).join("");
    if(orgSel) orgSel.innerHTML='<option value="">Minden szervezet</option>'+orgs.filter(scope).filter(x=>x.entityClass!=="activity").sort((a,b)=>collator.compare(a.name||"",b.name||"")).map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("");
    const acts=uniq([...orgs.filter(x=>x.entityClass!=="activity"),...education,...events].filter(scope).flatMap(activitiesOf));
    if(actSel) actSel.innerHTML='<option value="">Minden tevékenység</option>'+acts.map(x=>`<option>${esc(x)}</option>`).join("");
    if(progSel) progSel.innerHTML='<option value="">Minden program</option>'+events.filter(e=>scope(e)&&eventTime.upcomingEvent(e)).sort(eventTime.compareEvents).map(x=>`<option value="${esc(x.id)}">${esc(x.name||x.title)}</option>`).join("");
    for(const [select, value] of priorSelections){
      if(select && [...select.options].some(option=>option.value===value)) select.value=value;
    }
  }

  function filters(){
    return {
      region: $("#countryRegion")?.value || activeRegion || "",
      city: $("#countryCity")?.value || "",
      org: $("#countryOrganization")?.value || "",
      activity: $("#countryActivity")?.value || "",
      program: $("#countryProgram")?.value || "",
      contact: norm($("#countryContact")?.value||""),
      address: norm($("#countryAddress")?.value||""),
      query: norm($("#countryQuery")?.value||"")
    };
  }

  function matchesQuery(query, fields){
    if(!query) return true;
    const hay=norm(fields.filter(Boolean).join(" ")).replace(/[\p{L}]+/gu,queryToken);
    return query.replace(/[\p{L}]+/gu,queryToken).split(/\s+/).every(token=>hay.includes(token));
  }

  function matchesRecordQuery(query,row,fields,providers=[]){
    if(iso!=="nl" || !query) return matchesQuery(query,fields);
    const key=wordFold(query);
    const city=nlCityNames.get(key);
    if(city) return inCity(row,city);
    const orgId=nlOrgLabels.get(key);
    // Exact known acronyms must not match unrelated street substrings.
    if(orgId) return row.id===orgId || providers.some(provider=>provider.id===orgId);
    const localNames=cityNames(row).includes("Den Haag")?["Hága","The Hague"]:[];
    return matchesQuery(key,[...fields,...localNames,...(nlOrgAliases.get(row.id)||[]),
      ...providers.flatMap(provider=>nlOrgAliases.get(provider.id)||[])]);
  }

  function matchesAddress(query,row,fields){
    if(!query) return true;
    const city=iso==="nl" && nlCityNames.get(wordFold(query));
    return city ? inCity(row,city) : norm(fields.filter(Boolean).join(" ")).includes(query);
  }

  function matchingOrg(o,f){
    if(o.entityClass==="activity") return false;
    if(f.region && regionOf(o)!==f.region) return false;
    if(!inCity(o,f.city)) return false;
    if(f.org && o.id!==f.org) return false;
    if(!matchesActivity(f.activity,[o])) return false;
    if(!matchesContact(f.contact,[o])) return false;
    if(!matchesAddress(f.address,o,[o.address,o.city,o.region,o.state,...(o.serviceLocations||[]).flatMap(x=>[x.address,x.city,x.label])])) return false;
    if(f.program && !eventOrgIds(eventById.get(f.program)).includes(o.id)) return false;
    if(!matchesRecordQuery(f.query,o,[o.name,o.city,o.region,o.state,o.type,o.intro,o.summary,o.email,o.phone,o.address,...activitiesOf(o),...(o.targetGroups||[])])) return false;
    return true;
  }

  function renderOrganizations(){
    const f=filters();
    const list=orgs.filter(o=>matchingOrg(o,f)).sort((a,b)=>collator.compare(a.name||"",b.name||""));
    const grid=$("#countryOrgGrid"), count=$("#countryOrgCount"), empty=$("#countryOrgEmpty");
    if(count) count.textContent=`${list.length} találat`;
    if(grid) grid.innerHTML=list.map(card).join("");
    if(empty) empty.hidden=!!list.length;
    updateRegionMap(list);
  }

  function matchingEducation(x,f){
    if(f.org && x.parentOrganizationId!==f.org) return false;
    if(f.region && regionOf(x)!==f.region) return false;
    if(!inCity(x,f.city)) return false;
    // A selected event does not imply a relation to a course at the same provider.
    if(f.program) return false;
    const providers=providerRows([x.parentOrganizationId]);
    if(!matchesActivity(f.activity,[x])) return false;
    if(!matchesContact(f.contact,[x,...providers])) return false;
    if(!matchesAddress(f.address,x,[x.venue,x.address,x.city,x.region,x.state])) return false;
    if(!matchesRecordQuery(f.query,x,[x.name,x.city,x.region,x.type,x.intro,x.summary,x.venue],providers)) return false;
    return true;
  }
  function renderEducation(){
    const f=filters();
    const list=education.filter(x=>matchingEducation(x,f)).sort((a,b)=>collator.compare(a.name||"",b.name||""));
    const grid=$("#countryEducationGrid"), count=$("#countryEducationCount"), empty=$("#countryEducationEmpty");
    if(count) count.textContent=`${list.length} találat`;
    if(grid) grid.innerHTML=list.map(x=>`<article class="card"><div class="meta">${esc(regionLabel(regionOf(x)))} · ${esc(x.city||"")}</div><h3>${esc(x.name)}</h3><p>${esc(x.summary||x.intro||x.type||"Magyar oktatási lehetőség")}</p><div class="links"><a href="education/${encodeURIComponent(x.id)}.html">Teljes adatlap →</a>${x.website?`<a href="${esc(x.website)}" target="_blank" rel="noopener external">Weboldal</a>`:""}</div></article>`).join("");
    if(empty){
      empty.textContent=f.program ? "A kiválasztott program nem oktatási szűrő. Más oktatási lehetőségekhez töröld a programszűrőt." : "Nincs a szűrésnek megfelelő oktatási lehetőség.";
      empty.hidden=!!list.length;
    }
  }
  function matchingEvent(e,f,now){
    if(!eventTime.upcomingEvent(e, now)) return false;
    if(f.region && regionOf(e)!==f.region) return false;
    if(!inCity(e,f.city)) return false;
    const providers=providerRows(eventOrgIds(e));
    if(!matchesActivity(f.activity,[e])) return false;
    if(!matchesContact(f.contact,[e,...providers])) return false;
    if(f.program && e.id!==f.program) return false;
    if(f.org && !(e.organizerId===f.org||e.organizationId===f.org)) return false;
    if(!matchesAddress(f.address,e,[e.address,e.venue,e.city,e.region])) return false;
    if(!matchesRecordQuery(f.query,e,[e.name,e.title,e.organizer,e.city,e.region,e.venue,e.description,...(e.categories||[])],providers)) return false;
    return true;
  }

  function matchingEvents(f,now){
    return events.filter(e=>matchingEvent(e,f,now)).sort(eventTime.compareEvents);
  }

  let eventMonth, eventMonthLoading, lastEventList;
  function renderEvents(eventList){
    lastEventList=eventList;
    const grid=$("#countryEventGrid"), count=$("#countryEventCount"), empty=$("#countryEventEmpty");
    if(events.length && grid && !eventMonthLoading) {
      eventMonthLoading=import("./event-month.mjs?v=1").then(({mountEventMonth})=>{
        eventMonth=mountEventMonth(grid,()=>renderEvents(lastEventList));
        renderEvents(lastEventList);
      }).catch(()=>{});
    }
    const list=eventMonth?.select(eventList) || eventList;
    if(count) count.textContent=`${eventList.length} közelgő program`;
    if(grid) grid.innerHTML=list.map(e=>`<article class="event"><div class="date">${esc(eventTime.localEventRange(e))}</div><h3>${esc(e.name||e.title)}</h3><p>${esc([e.organizer,e.city,e.venue].filter(Boolean).join(" · "))}</p><div class="event-links"><a href="events/${encodeURIComponent(e.id)}.html">Program részletei →</a>${e.sourceUrl?`<a href="${esc(e.sourceUrl)}" target="_blank" rel="noopener external">Eredeti forrás</a>`:""}</div></article>`).join("");
    if(empty) empty.hidden=!!list.length || !!eventMonth?.active();
  }

  function renderDirectoryResults(f,matchingEventList){
    const matchedOrgs=orgs.filter(o=>matchingOrg(o,f));
    const matchedEducation=education.filter(x=>matchingEducation(x,f));
    const orgList=matchedOrgs.slice(0,12);
    const eduList=matchedEducation.slice(0,8);
    const eventList=matchingEventList.slice(0,8);
    const root=$("#countryDirectoryResults"), count=$("#countryDirectoryCount");
    const total=matchedOrgs.length+matchedEducation.length+matchingEventList.length;
    const shown=orgList.length+eduList.length+eventList.length;
    if(count) count.textContent=`${total} közvetlen találat az aktuális szűrésben${shown<total?` · ${shown} az előnézetben; a teljes listák lejjebb találhatók.`:""}`;
    if(!root) return;
    const snippet = (value, fallback) => {
      const plain=String(value||"").replace(/<[^>]*>/g," ").replace(/\s+/g," ").trim();
      return esc(plain ? (plain.length>190 ? plain.slice(0,187).trimEnd()+"…" : plain) : fallback);
    };
    const card = (kind, id, title, location, description, date) => {
      const path=kind==="Program"?"events":kind==="Oktatás"?"education":"organizations";
      const dateLine=date ? `<span class="directory-card-date">Időpont: ${esc(date)}</span>` : "";
      return `<a class="directory-result directory-result-card" href="${path}/${encodeURIComponent(id)}.html">
        <span class="directory-card-kind">${esc(kind)}</span>
        <strong class="directory-card-title">${esc(title)}</strong>
        <span class="directory-card-location">${esc(location||"Helyszín nincs megadva")}</span>
        ${dateLine}
        <span class="directory-card-description">${description}</span>
        <span class="directory-card-action">Adatlap megnyitása <span aria-hidden="true">→</span></span>
      </a>`;
    };
    root.innerHTML=[
      ...orgList.map(o=>card("Szervezet",o.id,o.name,[o.city,regionLabel(regionOf(o))].filter(Boolean).join(" · "),snippet(o.summary||o.intro||o.description,"Szervezeti adatlap és ellenőrzött elérhetőségek."),"")),
      ...eduList.map(x=>card("Oktatás",x.id,x.name,[x.city,regionLabel(regionOf(x))].filter(Boolean).join(" · "),snippet(x.summary||x.intro||x.description,"Oktatási intézmény adatai és elérhetőségei."),"")),
      ...eventList.map(e=>card("Program",e.id,e.name||e.title,[e.city,e.venue].filter(Boolean).join(" · "),snippet(e.description||e.summary||e.intro,"A program részletei és forrásai az adatlapon."),eventTime.localEventRange(e)))
    ].join("");
  }

  function apply(){
    const f=filters();
    const eventList=matchingEvents(f,Date.now());
    renderDirectoryResults(f,eventList);
    renderOrganizations();
    renderEducation();
    renderEvents(eventList);
  }

  function regionCounts(){
    const m={};
    for(const o of orgs){
      if(o.entityClass==="activity") continue;
      const r=regionOf(o);
      if(r && r!=="Régió nélkül") m[r]=(m[r]||0)+1;
    }
    return m;
  }
  function updateRegionMap(filtered){
    const counts=regionCounts();
    const filteredCounts={};
    for(const o of (filtered||orgs)){
      if(o.entityClass==="activity") continue;
      const r=regionOf(o); if(r) filteredCounts[r]=(filteredCounts[r]||0)+1;
    }
    $$(".country-region-button").forEach(b=>{
      const r=b.dataset.region;
      const n=counts[r]||0;
      const filteredN=filteredCounts[r]||0;
      b.classList.toggle("active",r===activeRegion);
      b.classList.toggle("muted-by-filter",filtered && filteredN===0);
      const c=b.querySelector(".map-count"); if(c)c.textContent=n;
      b.title=`${regionLabel(r)} – ${n} ${regionalRecordLabel}`;
      b.setAttribute("aria-pressed",String(r===activeRegion));
    });
    const s=$("#countryMapSummary");
    if(s) s.textContent=activeRegion ? `${regionLabel(activeRegion)}: ${counts[activeRegion]||0} ${regionalRecordLabel}` : `${Object.values(counts).reduce((a,b)=>a+b,0)} ${regionalRecordLabel} a területi bontásban`;
  }

  function bindCountryMapController(obj, surface){
    const viewport=obj.closest(".country-map-viewport");
    if(!viewport || !surface) return;
    const interaction=obj===surface?viewport:surface;
    const toolbar=viewport.parentElement?.querySelector(".country-map-toolbar");
    const zoomIn=toolbar?.querySelector("[data-country-map-zoom-in]");
    const zoomOut=toolbar?.querySelector("[data-country-map-zoom-out]");
    const resetBtn=toolbar?.querySelector("[data-country-map-reset]");
    const status=toolbar?.querySelector("[data-country-map-status]");
    const pointers=new Map();
    let scale=1, x=0, y=0, dragStart=null, pinchStart=null, moved=false;
    const MIN=1, MAX=6, STEP=.5;

    if(toolbar && !toolbar.querySelector("[data-map-fullscreen]")){
      const container=viewport.closest(".country-map-interactive")||viewport;
      const fullscreen=document.createElement("button");
      fullscreen.type="button";
      fullscreen.dataset.mapFullscreen="";
      fullscreen.textContent="⛶";
      fullscreen.title="Térkép teljes képernyőn";
      fullscreen.setAttribute("aria-label",fullscreen.title);
      const syncFullscreen=()=>{
        const active=document.fullscreenElement===container||container.classList.contains("map-fullscreen-fallback");
        fullscreen.textContent=active?"×":"⛶";
        fullscreen.title=active?"Teljes képernyő bezárása":"Térkép teljes képernyőn";
        fullscreen.setAttribute("aria-label",fullscreen.title);
        document.body.classList.toggle("map-fullscreen-open",active);
      };
      const isFullscreen=()=>document.fullscreenElement===container||container.classList.contains("map-fullscreen-fallback");
      finishCountryMapSelection=async()=>{
        if(!isFullscreen()) return;
        try{
          if(document.fullscreenElement===container) await document.exitFullscreen?.();
        }finally{
          container.classList.remove("map-fullscreen-fallback");
          syncFullscreen();render();
        }
      };
      fullscreen.addEventListener("click",async()=>{
        if(isFullscreen()){
          await finishCountryMapSelection().catch(()=>{});
          return;
        }else if(container.requestFullscreen){
          try{await container.requestFullscreen();}catch(_){container.classList.add("map-fullscreen-fallback");}
        }else container.classList.add("map-fullscreen-fallback");
        syncFullscreen();render();
      });
      document.addEventListener("fullscreenchange",()=>{syncFullscreen();render();});
      toolbar.appendChild(fullscreen);
    }
    function clamp(){
      const rect=viewport.getBoundingClientRect();
      const maxX=Math.max(0,rect.width*(scale-1)/2);
      const maxY=Math.max(0,rect.height*(scale-1)/2);
      x=Math.max(-maxX,Math.min(maxX,x)); y=Math.max(-maxY,Math.min(maxY,y));
      if(scale<=1){x=0;y=0;}
    }
    function render(){
      clamp();
      obj.style.transform=`translate3d(${x}px,${y}px,0) scale(${scale})`;
      surface.style.touchAction=scale>1?"none":"pan-y";
      viewport.classList.toggle("is-zoomed",scale>1);
      if(status) status.textContent=`${Math.round(scale*100)}%`;
      if(zoomOut) zoomOut.disabled=scale<=MIN;
      if(zoomIn) zoomIn.disabled=scale>=MAX;
    }
    function setScale(next, clientX, clientY){
      const old=scale; scale=Math.max(MIN,Math.min(MAX,next));
      if(clientX!=null && clientY!=null && old!==scale){
        const r=viewport.getBoundingClientRect(), dx=clientX-(r.left+r.width/2), dy=clientY-(r.top+r.height/2), ratio=scale/old;
        x=dx-(dx-x)*ratio; y=dy-(dy-y)*ratio;
      }
      render();
    }
    function reset(){scale=1;x=0;y=0;pointers.clear();dragStart=null;pinchStart=null;render();}
    zoomIn?.addEventListener("click",()=>setScale(scale+STEP));
    zoomOut?.addEventListener("click",()=>setScale(scale-STEP));
    resetBtn?.addEventListener("click",reset);
    const point=e=>({x:e.clientX,y:e.clientY});
    interaction.addEventListener("pointerdown",e=>{
      pointers.set(e.pointerId,point(e)); moved=false;
      if(obj!==surface){try{surface.setPointerCapture(e.pointerId);}catch(_){}}
      if(pointers.size===1 && scale>1){dragStart={px:e.clientX,py:e.clientY,x,y};viewport.classList.add("is-dragging");}
      else if(pointers.size===2){const p=[...pointers.values()];pinchStart={distance:Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y),scale};dragStart=null;viewport.classList.add("is-dragging");}
    });
    interaction.addEventListener("pointermove",e=>{
      if(!pointers.has(e.pointerId)) return;
      pointers.set(e.pointerId,point(e));
      if(pointers.size===2){
        const p=[...pointers.values()], distance=Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y), cx=(p[0].x+p[1].x)/2, cy=(p[0].y+p[1].y)/2;
        if(pinchStart?.distance){setScale(pinchStart.scale*distance/pinchStart.distance,cx,cy);moved=true;e.preventDefault();}
      }else if(dragStart && scale>1){
        const dx=e.clientX-dragStart.px, dy=e.clientY-dragStart.py;
        if(Math.abs(dx)+Math.abs(dy)>4)moved=true;
        x=dragStart.x+dx;y=dragStart.y+dy;render();e.preventDefault();
      }
    },{passive:false});
    function endPointer(e){pointers.delete(e.pointerId);if(obj!==surface){try{surface.releasePointerCapture(e.pointerId);}catch(_){}}if(pointers.size<2)pinchStart=null;if(!pointers.size){dragStart=null;viewport.classList.remove("is-dragging");}}
    interaction.addEventListener("pointerup",endPointer);
    interaction.addEventListener("pointercancel",endPointer);
    interaction.addEventListener("click",e=>{if(moved){e.preventDefault();e.stopPropagation();moved=false;}},true);
    interaction.addEventListener("wheel",e=>{if(!(e.ctrlKey||e.metaKey||scale>1))return;e.preventDefault();setScale(scale+(e.deltaY<0?STEP:-STEP),e.clientX,e.clientY);},{passive:false});
    window.addEventListener("resize",render,{passive:true});
    window.addEventListener("orientationchange",render,{passive:true});
    render();
  }

  function bindSubdivisionSvg(){
    const obj=$("#countrySubdivisionMap");
    if(!obj) return;
    const decorate=()=>{
      const inline=obj.namespaceURI==="http://www.w3.org/2000/svg";
      const doc=inline?obj.ownerDocument:obj.contentDocument;
      const surface=inline?obj:doc?.documentElement;
      if(!surface || surface.dataset.dorappCountryMapBound) return;
      surface.dataset.dorappCountryMapBound="true";
      bindCountryMapController(obj,surface);
      const buttons=$$(".country-region-button");
      const byMapName=new Map();
      for(const b of buttons){
        const mapNames=(b.dataset.mapRegions||b.dataset.mapRegion||b.querySelector("span")?.textContent||"").split("|");
        for(const mapName of mapNames) byMapName.set(norm(mapName),b);
      }
      const ns="http://www.w3.org/2000/svg";
      const regionalAtlas=["at","nl","us"].includes(iso);
      const populated=regionalAtlas?"#a8c0aa":"#7b1d24";
      const empty=regionalAtlas?"#e9e5db":"#e2e3e5";
      const hover=regionalAtlas?"#bfd4c0":"#111";
      surface.querySelectorAll("[data-region]").forEach(path=>{
        const mapName=path.getAttribute("data-region")||"";
        const button=byMapName.get(norm(mapName));
        const count=Number(button?.querySelector(".map-count")?.textContent||0);
        const fill=count>0?populated:empty;
        const stroke=regionalAtlas?"#52715f":"#fff";
        path.style.fill=fill;
        path.style.stroke=stroke;
        path.style.strokeWidth=regionalAtlas?"1.75":"1.5";
        path.style.transition="fill .14s ease";
        if(!button) return;
        path.style.cursor="pointer";
        path.setAttribute("tabindex","0");
        path.setAttribute("role","button");
        path.setAttribute("aria-label",(button.querySelector("span")?.textContent||mapName)+": "+count+" "+regionalRecordLabel);
        const activate=()=>button.click();
        path.addEventListener("click",activate);
        path.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();activate();}});
        path.addEventListener("mouseenter",()=>{path.style.fill=hover;});
        path.addEventListener("mouseleave",()=>{path.style.fill=fill;});
        if(regionalAtlas){
          path.addEventListener("focus",()=>{path.style.stroke="#183f35";path.style.strokeWidth="4";});
          path.addEventListener("blur",()=>{path.style.stroke=stroke;path.style.strokeWidth="1.75";});
        }
        try{
          const box=path.getBBox();
          if(box.width>8 && box.height>8){
            const t=doc.createElementNS(ns,"text");
            t.setAttribute("x",String(box.x+box.width/2));
            t.setAttribute("y",String(box.y+box.height/2));
            t.setAttribute("text-anchor","middle");
            t.setAttribute("dominant-baseline","central");
            t.setAttribute("font-family","Arial, sans-serif");
            t.setAttribute("font-weight","800");
            t.setAttribute("font-size",String(Math.max(8,Math.min(18,Math.min(box.width,box.height)*.28))));
            t.setAttribute("fill",regionalAtlas?"#203c31":count>0?"#fff":"#555");
            t.setAttribute("stroke",fill);
            t.setAttribute("stroke-width","2.5");
            t.setAttribute("paint-order","stroke");
            t.setAttribute("pointer-events","none");
            t.setAttribute("aria-hidden","true");
            if(button.dataset.mapLabel && norm(button.dataset.mapLabel)!==norm(mapName)) return;
            t.textContent=String(count);
            path.parentNode.appendChild(t);
          }
        }catch(_){}
      });
    };
    if(obj.namespaceURI==="http://www.w3.org/2000/svg") decorate();
    else {
      obj.addEventListener("load",decorate);
      if(obj.contentDocument?.querySelector("svg")) decorate();
    }
  }

  function syncCityUrl(){
    const url=new URL(location.href);
    const city=$("#countryCity")?.value;
    if(city) url.searchParams.set("city",city); else url.searchParams.delete("city");
    if(url.href!==location.href) history.replaceState(history.state,"",url);
  }

  function bindRegionMap(){
    $$(".country-region-button").forEach(b=>b.addEventListener("click",async()=>{
      const r=b.dataset.region;
      activeRegion=activeRegion===r?"":r;
      const sel=$("#countryRegion"); if(sel)sel.value=activeRegion;
      buildOptions(); syncCityUrl(); apply();
      await finishCountryMapSelection().catch(()=>{});
      const results=$("#kereso");
      results?.focus({preventScroll:true});
      results?.scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"});
    }));
    $("#countryAllRegions")?.addEventListener("click",()=>{activeRegion="";if($("#countryRegion"))$("#countryRegion").value="";buildOptions();apply();});
  }

  function bindFilters(){
    const ids=["#countryRegion","#countryCity","#countryOrganization","#countryActivity","#countryProgram","#countryContact","#countryAddress","#countryQuery"];
    ids.forEach(id=>$(id)?.addEventListener(id.includes("Region")||id.includes("City")||id.includes("Organization")||id.includes("Activity")||id.includes("Program")?"change":"input",()=>{
      if(id==="#countryRegion") activeRegion=$("#countryRegion").value;
      if(id==="#countryRegion"){ buildOptions(); }
      if(id==="#countryCity"||id==="#countryRegion") syncCityUrl();
      apply();
    }));
    $("#countryReset")?.addEventListener("click",()=>{
      activeRegion="";
      ids.forEach(id=>{const el=$(id);if(el)el.value="";});
      const url = new URL(location.href);
      url.searchParams.delete("city");
      url.searchParams.delete("q");
      history.replaceState(history.state,"",url);
      buildOptions(); apply();
    });
  }

  function restoreSearchFilters(){
    const parameters = new URLSearchParams(location.search);
    const city = norm(parameters.get("city") || "");
    const cityField = $("#countryCity");
    if(city && cityField){
      const option = [...cityField.options].find(item => norm(item.value) === norm(cityLabel(city)));
      if(option) cityField.value = option.value;
    }
    const queryField = $("#countryQuery");
    if(queryField) queryField.value = (parameters.get("q") || "").trim().slice(0,200);
  }

  function preservePublishedDirectory(){
    const notice=document.createElement("p");
    notice.className="country-status-banner";
    notice.setAttribute("role","alert");
    notice.textContent="A szűrők most nem tölthetők be. A közzétett adatlapok továbbra is megnyithatók. A szűréshez töltsd újra az oldalt.";
    (document.querySelector("#content")||document.querySelector("main")||document.body).prepend(notice);
    for(const control of $$("#kereso input,#kereso select,#kereso button,.country-region-button,#countryAllRegions,.country-map-toolbar button")){
      control.disabled=true;
    }
  }

  async function init(){
    try{
      eventTime = await import("./event-time.mjs?v=20261217-range");
    }catch(error){
      console.error("[DORAPP] Country directory module unavailable",iso,error);
      return preservePublishedDirectory();
    }
    const base=`../../data/countries/${iso}`;
    const expected = await fetch("../../data/countries/datasets.json",{cache:"no-cache",signal:AbortSignal.timeout?.(7000)})
      .then(r=>r.ok ? r.json() : null)
      .then(data=>Array.isArray(data?.[iso]) ? new Set(data[iso]) : null)
      .catch(()=>null);
    const fields = {"organizations.json":["organizations","items"],"education.json":["institutions","education","items"],"events.json":["events","items"]};
    const absent = [];
    let failed = false;
    let registryPromise;
    async function expectedZero(filename){
      registryPromise ||= fetch("../../data/global.json",{cache:"no-cache",signal:AbortSignal.timeout?.(7000)})
        .then(r=>r.ok ? r.json() : null)
        .then(data=>data?.countries?.find(c=>c.iso2 === iso)?.counts)
        .catch(()=>null);
      const key = {"organizations.json":"entities","education.json":"education","events.json":"events"}[filename];
      return (await registryPromise)?.[key] === 0;
    }
    async function loadDataset(filename, fallback){
      if(expected && !expected.has(filename)){
        absent.push(filename);
        return fallback;
      }
      try {
        const response=await fetch(base+"/"+filename,{cache:"no-store",signal:AbortSignal.timeout?.(7000)});
        if(response.status === 404 && !expected && await expectedZero(filename)){
          absent.push(filename);
          return fallback;
        }
        if(!response.ok) throw new Error("HTTP "+response.status);
        const data=await response.json();
        if(!data || !fields[filename].some(key=>Array.isArray(data[key]))) throw new Error("Invalid dataset");
        return data;
      } catch(error) {
        console.error("[DORAPP] Country dataset unavailable",iso,filename,error);
        failed=true;
        return fallback;
      }
    }
    const [o,e,v]=await Promise.all([
      loadDataset("organizations.json",{organizations:[]}),
      loadDataset("education.json",{institutions:[]}),
      loadDataset("events.json",{events:[]})
    ]);
    if(failed) return preservePublishedDirectory();
    if(absent.length){
      const labels = {"organizations.json":"szervezetek","education.json":"oktatás","events.json":"programok"};
      const note = document.createElement("p");
      note.className = "country-status-banner";
      note.textContent = "Ehhez az országhoz még nincs közzétett adat az alábbi területeken: " + absent.map(key=>labels[key]).join(", ") + ".";
      (document.querySelector("#content")||document.querySelector("main")||document.body).prepend(note);
    }
    orgs=o.organizations||o.items||[];
    education=e.institutions||e.education||e.items||[];
    events=v.events||v.items||[];
    orgById=new Map(orgs.filter(o=>o.entityClass!=="activity").map(o=>[o.id,o]));
    eventById=new Map(events.map(e=>[e.id,e]));
    regionNames=Object.fromEntries((o.states||o.regions||[]).filter(x=>x?.id).map(x=>[x.id,x.name||x.label||x.id]));
    if(iso==="us"){
      // The generated atlas knows about all states, including states without records.
      for(const button of $$(".country-region-button")){
        const region=button.dataset.region;
        if(region && !Object.hasOwn(regionNames,region)) regionNames[region]=button.querySelector("span")?.textContent || region;
      }
    }
    buildOptions();
    restoreSearchFilters();
    bindRegionMap();
    bindSubdivisionSvg();
    bindFilters();
    void import("./autocomplete.mjs?v=2").then(({attachSuggestions})=>{
      const scope=row=>(!activeRegion||regionOf(row)===activeRegion)&&inCity(row,$("#countryCity")?.value);
      const records=()=>[...orgs,...education,...events.filter(eventTime.upcomingEvent)].filter(scope);
      const aliases=label=>{
        if(iso==="at"&&label==="Wien")return ["Bécs","Vienna"];
        if(iso==="nl"&&label==="Den Haag")return ["Hága","The Hague"];
        return [];
      };
      function exactLocalCitySuggestion(query,list){
        const city=iso==="nl"&&nlCityNames.get(wordFold(query));
        return city ? (list.some(row=>inCity(row,city))?[city]:[]) : null;
      }
      attachSuggestions($("#countryQuery"),query=>{
        const list=records();
        const cityChoices=exactLocalCitySuggestion(query,list);
        if(cityChoices!==null)return cityChoices;
        const orgId=iso==="nl"&&nlOrgLabels.get(wordFold(query));
        if(orgId) return list.filter(row=>row.id===orgId)
          .map(row=>({label:row.name,hint:nlOrgAliases.get(orgId).join(" ")}));
        return list.flatMap(row=>[
          {label:row.name||row.title,hint:iso==="nl"?(nlOrgAliases.get(row.id)||[]).join(" "):""},
          ...cityNames(row),...activitiesOf(row)
        ]);
      },{aliases});
      attachSuggestions($("#countryAddress"),query=>{
        const list=records();
        return exactLocalCitySuggestion(query,list) ?? list.flatMap(row=>
          [row.address,row.venue,...cityNames(row),...(row.serviceLocations||[]).map(place=>place?.address)]);
      },{aliases});
      attachSuggestions($("#countryContact"),()=>[...orgs,...education].filter(scope)
        .flatMap(contactFields),{min:3,matchPhone:true});
    }).catch(()=>{});
    apply();
  }
  requestAnimationFrame(()=>requestAnimationFrame(init));
})();

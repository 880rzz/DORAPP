(()=> {
  const GA_ID="G-1FC22JEX2F";
  const CONSENT_KEY="dorapp_analytics_consent";
  const GA_DISABLE_KEY="ga-disable-"+GA_ID;
  window[GA_DISABLE_KEY]=true;
  let focusAfterConsent=null;
  function getConsent(){
    try { return localStorage.getItem(CONSENT_KEY); }
    catch { return null; }
  }

  window.dataLayer=window.dataLayer||[];
  window.gtag=window.gtag||function(){window.dataLayer.push(arguments)};
  gtag("consent","default",{
    analytics_storage:"denied",
    ad_storage:"denied",
    ad_user_data:"denied",
    ad_personalization:"denied",
    wait_for_update:500
  });

  function analyticsConsent(value){
    gtag("consent","update",{
      analytics_storage:value,
      ad_storage:"denied",
      ad_user_data:"denied",
      ad_personalization:"denied"
    });
  }

  function clearAnalyticsCookies(){
    const host=location.hostname;
    const domains=[host,"."+host];
    const parts=host.split(".");
    if(parts.length>2) domains.push("."+parts.slice(-2).join("."));
    document.cookie.split(";").map(v=>v.split("=")[0].trim()).filter(name=>name==="_ga"||name.startsWith("_ga_")).forEach(name=>{
      document.cookie=`${name}=; Max-Age=0; path=/; SameSite=Lax`;
      domains.forEach(domain=>{document.cookie=`${name}=; Max-Age=0; path=/; domain=${domain}; SameSite=Lax`;});
    });
  }

  function loadAnalytics(){
    // Do not load measurement on an atlas search URL, even with stored consent.
    if(window.__dorappGaLoaded || new URLSearchParams(location.search).has("q")) return;
    window.__dorappGaLoaded=true;
    gtag("js",new Date());
    gtag("config",GA_ID,{page_location:location.origin+location.pathname,anonymize_ip:true,allow_google_signals:false,allow_ad_personalization_signals:false});
    const s=document.createElement("script");
    s.async=true;
    s.src="https://www.googletagmanager.com/gtag/js?id="+encodeURIComponent(GA_ID);
    document.head.appendChild(s);
  }

  function setConsent(value){
    try { localStorage.setItem(CONSENT_KEY,value); } catch {}
    window[GA_DISABLE_KEY]=value!=="granted";
    analyticsConsent(value);
    if(value==="granted") loadAnalytics();
    else clearAnalyticsCookies();
    const banner=document.querySelector(".consent-banner");
    if(banner) banner.remove();
    document.body.classList.remove("consent-open");
    if(focusAfterConsent?.isConnected) focusAfterConsent.focus();
    focusAfterConsent=null;
  }

  function showConsent(trigger){
    const open=document.querySelector(".consent-banner");
    if(open){
      if(trigger) { focusAfterConsent=trigger; open.querySelector(".consent-reject").focus(); }
      return;
    }
    focusAfterConsent=trigger||null;
    document.body.classList.add("consent-open");
    const wrap=document.createElement("div");
    wrap.className="consent-banner";
    wrap.setAttribute("role","dialog");
    wrap.setAttribute("aria-label","Analitikai sütik beállítása");
    wrap.innerHTML='<div class="consent-copy"><strong>Adatvédelmi beállítások</strong><p>Az oldal alapfunkciói követés nélkül működnek. A Google Analytics csak az Ön hozzájárulása után töltődik be. <a href="/impresszum.html#adatvedelem">Adatvédelem</a></p></div><div class="consent-actions"><button type="button" class="consent-reject">Csak szükséges</button><button type="button" class="consent-accept">Analitika engedélyezése</button></div>';
    document.body.appendChild(wrap);
    wrap.querySelector(".consent-reject").addEventListener("click",()=>setConsent("denied"));
    wrap.querySelector(".consent-accept").addEventListener("click",()=>setConsent("granted"));
    if(trigger) wrap.querySelector(".consent-reject").focus();
  }

  function initConsent(){
    const saved=getConsent();
    if(saved==="granted"){
      window[GA_DISABLE_KEY]=false;
      analyticsConsent("granted");
      loadAnalytics();
    }else if(saved!=="denied") showConsent();

    const footer=document.querySelector("footer .footer-grid");
    if(footer && !document.querySelector(".consent-settings")){
      const b=document.createElement("button");
      b.type="button";
      b.className="consent-settings";
      b.textContent="Adatvédelmi beállítások";
      b.addEventListener("click",()=>showConsent(b));
      (footer.querySelector(".footer-nav") || footer).appendChild(b);
    }
  }

  function initAtlasBrand(){
    const brand=document.querySelector(".topbar .brand");
    if(!brand || brand.querySelector(".brand-wordmark")) return;
    const mark=document.createElement("span");
    mark.className="mark";
    mark.setAttribute("aria-hidden","true");
    const wordmark=document.createElement("span");
    wordmark.className="brand-wordmark";
    wordmark.textContent="DORAPP";
    const subtitle=document.createElement("small");
    subtitle.textContent="DIASZPÓRA TÉRKÉP";
    wordmark.appendChild(subtitle);
    brand.replaceChildren(mark,wordmark);
  }

  function initMobileNav(){
    const row=document.querySelector(".navrow");
    const nav=row?.querySelector("nav");
    if(!row||!nav||row.querySelector(".menu-toggle")) return;
    if(!nav.id) nav.id="site-nav";
    if(!nav.hasAttribute("aria-label")) nav.setAttribute("aria-label","Fő navigáció");
    const btn=document.createElement("button");
    btn.type="button";
    btn.className="menu-toggle";
    btn.setAttribute("aria-expanded","false");
    btn.setAttribute("aria-controls",nav.id);
    btn.setAttribute("aria-label","Menü megnyitása");
    btn.innerHTML='<span></span><span></span><span></span>';
    row.insertBefore(btn,nav);

    const close=(restoreFocus=false)=>{
      const wasOpen=btn.getAttribute("aria-expanded")==="true";
      btn.setAttribute("aria-expanded","false");
      btn.setAttribute("aria-label","Menü megnyitása");
      document.body.classList.remove("menu-open");
      if(wasOpen && restoreFocus) btn.focus();
    };
    btn.addEventListener("click",()=>{
      const open=btn.getAttribute("aria-expanded")==="true";
      if(open) close();
      else {
        btn.setAttribute("aria-expanded","true");
        btn.setAttribute("aria-label","Menü bezárása");
        document.body.classList.add("menu-open");
      }
    });
    nav.addEventListener("click",e=>{if(e.target.closest("a")) close()});
    document.addEventListener("keydown",e=>{
      if(e.key!=="Escape" || btn.getAttribute("aria-expanded")!=="true") return;
      const fromMenu=nav.contains(document.activeElement);
      if(fromMenu) e.preventDefault();
      close(fromMenu);
    });
    window.addEventListener("resize",()=>{if(window.innerWidth>900) close()},{passive:true});
  }


  function initSiteGuide(){
    const row=document.querySelector(".navrow");
    if(!row||row.querySelector(".site-guide-toggle")||typeof HTMLDialogElement==="undefined") return;
    const trigger=document.createElement("button");
    trigger.type="button";
    trigger.className="site-guide-toggle";
    trigger.setAttribute("aria-label","Súgó: hogyan működik a DÖR?");
    trigger.setAttribute("aria-haspopup","dialog");
    trigger.setAttribute("aria-controls","site-guide-dialog");
    trigger.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></svg>';
    const guide=document.createElement("dialog");
    guide.className="site-guide-dialog";
    guide.id="site-guide-dialog";
    guide.setAttribute("aria-labelledby","site-guide-title");
    const withinCountry=/^\/countries\/[a-z]{2}(?:\/|$)/.test(location.pathname);
    guide.innerHTML=`<form method="dialog" class="site-guide-dismiss"><button type="submit" class="site-guide-close" aria-label="Súgó bezárása" autofocus><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="m6 6 12 12M18 6 6 18"/></svg></button></form>
      <h2 id="site-guide-title">Hogyan működik a DÖR?</h2>
      <p>Magyar közösségeket, oktatási lehetőségeket és programokat találhatsz a világ minden tájáról.</p>
      <ol>
        <li><strong>Indulj a térképről.</strong> Válassz országot, vagy keress a főoldalon városra, szervezetre vagy programra.</li>
        <li><strong>Szűkítsd a keresést.</strong> Az országoldalon helyben kereshetsz. A menü külön a szervezetekhez, az oktatáshoz és a programokhoz visz.</li>
        <li><strong>Nézd meg a részleteket.</strong> Az adatlapon találod az ismert elérhetőségeket, időpontokat és forrásokat.</li>
      </ol>
      <p><a href="/forrasok.html">Részletes működési leírás és források</a> · <a href="/fejlesztesi-terv.html">Fejlesztési terv</a></p>`;
    if(withinCountry){
      const localNote=document.createElement("p");
      localNote.textContent="Másik országot keresel? A menü végén visszaléphetsz a világtérképhez.";
      guide.insertBefore(localNote,guide.lastElementChild);
    }
    // Keep visual and keyboard order aligned on both sides of the mobile menu breakpoint.
    const desktop=window.matchMedia("(min-width:901px)");
    const nav=row.querySelector(":scope > nav");
    const menu=row.querySelector(":scope > .menu-toggle");
    const positionTrigger=()=>{
      const next=desktop.matches&&nav ? nav.nextElementSibling : menu;
      if(next===trigger || (trigger.parentNode===row && trigger.nextElementSibling===next)) return;
      const focused=document.activeElement===trigger;
      row.insertBefore(trigger,next);
      if(focused) trigger.focus({preventScroll:true});
    };
    positionTrigger();
    desktop.addEventListener("change",positionTrigger);
    document.body.appendChild(guide);
    trigger.addEventListener("click",()=>{
      const toggle=row.querySelector(".menu-toggle[aria-expanded=true]");
      if(toggle) toggle.click();
      if(!guide.open)guide.showModal();
    });
    guide.addEventListener("close",()=>trigger.focus());
  }

  function initCompactFooter(){
    let footer=document.querySelector("footer");
    if(!footer){
      footer=document.createElement("footer");
      document.body.appendChild(footer);
    }
    const nav=document.createElement("nav");
    nav.className="footer-nav";
    nav.setAttribute("aria-label","Lábléc");
    const seen=new Set();
    function add(label,path){
      const url=new URL(path,location.href);
      if(seen.has(url.href)) return;
      seen.add(url.href);
      const link=document.createElement("a");
      link.href=url.pathname+url.search+url.hash;
      link.textContent=label;
      nav.appendChild(link);
    }
    // Keep contextual navigation (such as the parent country) and methodology.
    // The imprint is the single source for the team and its contact details.
    footer.querySelectorAll("a[href]").forEach(link=>{
      const url=new URL(link.href,location.href);
      if(url.origin===location.origin && url.pathname!=="/impresszum.html"){
        add(link.textContent.trim(),url.href);
      }
    });
    add("Impresszum","/impresszum.html");
    add("Adatvédelem","/impresszum.html#adatvedelem");
    const grid=document.createElement("div");
    grid.className="wrap footer-grid footer-compact";
    const name=document.createElement("strong");
    name.className="footer-name";
    name.textContent="DÖR – Diaszpóra Ökoszisztéma Rendszer";
    grid.append(name,nav);
    footer.replaceChildren(grid);
  }

  const SUBMISSION_ADDRESS = "marketing@kozpontiszovetseg.at";

  function initSubmissionMenu(rail){
    const choices = [
      {label:"Meglévő szervezet adatainak javítása", fields:["Ország és város","Szervezet neve és DÖR-adatlapja","Mi változott?","Hivatalos forrás"]},
      {label:"Új szervezet ajánlása", fields:["Ország és város","Szervezet neve","Mivel foglalkozik?","Hivatalos weboldal vagy nyilvános forrás"]},
      {label:"Esemény beküldése", fields:["Ország és város","Esemény neve","Szervező","Időpont és helyszín","Hivatalos eseménylink"]},
      {label:"Eseménylink beküldése", fields:["Nyilvános eseménylink"]}
    ];
    const disclosure=document.createElement("details");
    disclosure.className="submission-disclosure";
    const trigger=document.createElement("summary");
    trigger.className="submission-trigger";
    const icon=document.createElementNS("http://www.w3.org/2000/svg","svg");
    icon.setAttribute("viewBox","0 0 24 24");
    icon.setAttribute("aria-hidden","true");
    icon.setAttribute("focusable","false");
    const path=document.createElementNS("http://www.w3.org/2000/svg","path");
    path.setAttribute("d","M12 5v14M5 12h14");
    path.setAttribute("fill","none");
    path.setAttribute("stroke","currentColor");
    path.setAttribute("stroke-width","1.8");
    path.setAttribute("stroke-linecap","round");
    icon.append(path);
    trigger.append(icon,"Beküldés");

    const panel=document.createElement("div");
    panel.className="submission-panel";
    const heading=document.createElement("p");
    heading.className="submission-heading";
    heading.textContent="Mit szeretnél hozzáadni?";
    const help=document.createElement("p");
    help.className="submission-help";
    help.textContent="Válassz egy lehetőséget. Megnyílik egy előkészített e-mail, amit te küldesz el. Az adatokat közzététel előtt ellenőrizzük.";
    const links=document.createElement("ul");
    links.className="submission-options";
    for(const choice of choices){
      const entry=document.createElement("li");
      const link=document.createElement("a");
      const body="Jó napot kívánok!\r\n\r\n"+choice.fields.map(field=>field+": ").join("\r\n")+"\r\n";
      link.href="mailto:"+SUBMISSION_ADDRESS+"?subject="+encodeURIComponent("DÖR – "+choice.label)+"&body="+encodeURIComponent(body);
      link.textContent=choice.label;
      entry.append(link);
      links.append(entry);
    }
    const direct=document.createElement("p");
    direct.className="submission-help submission-direct";
    const email=document.createElement("a");
    email.href="mailto:"+SUBMISSION_ADDRESS;
    email.textContent=SUBMISSION_ADDRESS;
    direct.append("Közvetlenül is írhatsz: ",email);
    panel.append(heading,help,links,direct);
    disclosure.append(trigger,panel);
    rail.append(disclosure);

    disclosure.addEventListener("keydown",event=>{
      if(event.key!=="Escape" || !disclosure.open) return;
      event.preventDefault();
      disclosure.open=false;
      trigger.focus();
    });
    document.addEventListener("click",event=>{
      if(disclosure.open && !disclosure.contains(event.target)) disclosure.open=false;
    });
  }

  function initWhatsApp(){
    if(document.querySelector(".whatsapp-fab")) return;
    const link=document.createElement("a");
    const message="Üdvözlöm! A DORAPP-pal kapcsolatban szeretnék kérdezni.";
    link.className="whatsapp-fab";
    link.href="https://wa.me/4367761655592?text="+encodeURIComponent(message);
    link.target="_blank";
    link.rel="noopener external";
    link.setAttribute("aria-label","Írj nekünk WhatsAppon");
    link.title="Írj nekünk WhatsAppon";
    link.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" d="M5 17.4 3.6 21l3.9-1.1A9 9 0 1 0 5 17.4Z"/><path fill="currentColor" d="M9.3 7.4c-.5-.2-1 .1-1.3.5-.6.7-.7 1.7-.3 2.7.7 2 2.7 4 4.7 5 .9.4 2 .6 2.8-.1.4-.3.7-.8.6-1.3-.1-.2-.3-.3-.5-.4l-1.7-.8c-.2-.1-.4 0-.6.2l-.6.7c-1.3-.6-2.2-1.6-2.8-2.8l.6-.7c.2-.2.2-.4.1-.6L9.7 8c-.1-.3-.2-.5-.4-.6Z"/></svg>';
    // Place the shortcut immediately before the footer so its sticky position
    // returns to the document flow before it can cover any footer control.
    const rail=document.createElement("div");
    rail.className="dor-quick-actions";
    rail.append(link);
    initSubmissionMenu(rail);
    document.querySelector("footer").before(rail);
  }

  const FIT_TEXT_SELECTOR=".card h3,.global-organization-row h3,.global-event-card h3,.article-card strong,.directory-result strong,.country-region-button span";
  function fitLongCellText(root=document){
    const nodes=[];
    if(root.nodeType===1 && root.matches?.(FIT_TEXT_SELECTOR)) nodes.push(root);
    root.querySelectorAll?.(FIT_TEXT_SELECTOR).forEach(node=>nodes.push(node));
    nodes.forEach(node=>{
      const length=(node.textContent||"").trim().length;
      node.classList.toggle("fit-text-long",length>44 && length<=72);
      node.classList.toggle("fit-text-very-long",length>72);
    });
  }
  function styleExternalTextLinks(root=document){
    const selector=':is(main,footer) a[href^="http"]:not(.whatsapp-fab):not(.brand)';
    const links=[...(root.matches?.(selector) ? [root] : []), ...(root.querySelectorAll?.(selector) || [])];
    for(const a of links){
      if(a.querySelector("img,svg") || !a.textContent.trim()) continue;
      if(a.hostname === location.hostname || a.hostname === "www.diaszporaterkep.hu" || a.hostname === "diaszporaterkep.hu")continue;
      a.classList.add("atlas-external-text");
      if(!/↗\s*$/.test(a.textContent))continue;
      const walker=document.createTreeWalker(a,NodeFilter.SHOW_TEXT);
      let text,last;
      while((text=walker.nextNode())) if(text.nodeValue.trim()) last=text;
      if(last)last.nodeValue=last.nodeValue.replace(/\s*↗\s*$/,"");
    }
  }

  function initLongTextFitting(){
    fitLongCellText(document);
    styleExternalTextLinks(document);
    new MutationObserver(mutations=>{
      mutations.forEach(mutation=>mutation.addedNodes.forEach(node=>{
        if(node.nodeType===1){
          fitLongCellText(node);
          styleExternalTextLinks(node);
        }
      }));
    }).observe(document.body,{childList:true,subtree:true});
  }

  document.addEventListener("DOMContentLoaded",()=>{
    initAtlasBrand();
    initCompactFooter();
    initMobileNav();
    initSiteGuide();
    initConsent();
    initWhatsApp();
    initLongTextFitting();
  });
})();

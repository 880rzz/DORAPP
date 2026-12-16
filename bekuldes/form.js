'use strict';
/** Public directory snapshot: only display names, location and profile paths. */
var DorDirectory = (function () {
  'use strict';
  var HOST = 'https://www.diaszporaterkep.hu';
  var ROUTE = /^countries\/([a-z]{2})\/organizations\/([a-z0-9][a-z0-9-]{0,149})\.html$/;
  function clean(value, max) {
    return typeof value === 'string' && value.trim().length <= max &&
      !/[\x00-\x1f\x7f]/.test(value) ? value.trim() : '';
  }
  function parse(data) {
    if (!data || !Array.isArray(data.items) || data.items.length > 20000) throw Error('Invalid public index');
    var countries = new Map(), orgs = new Map();
    data.items.forEach(function (r) {
      if (r && r.type === 'country' && /^[a-z]{2}$/.test(r.country) && clean(r.label,160) &&
          r.href === 'countries/'+r.country+'/') countries.set(r.country, clean(r.label,160));
    });
    data.items.forEach(function (r) {
      var m = r && r.type === 'organization' && typeof r.href === 'string' && ROUTE.exec(r.href);
      if (!m || m[1] !== r.country || !countries.has(r.country) || !clean(r.label,160)) return;
      var city = clean(r.city,160);
      orgs.set(r.href,[r.country,city,clean(r.label,160),r.href]);
    });
    if (countries.size < 100 || !orgs.size) throw Error('Public index is incomplete');
    return {countries:Array.from(countries),orgs:Array.from(orgs.values())};
  }
  function eventLink(value) {
    var url = clean(value,1000);
    // Store plain text only. Never fetch, preview, or render as an HTML link.
    var m = /^https:\/\/([^/?#]+)(?:[/?#][^\s<>"\\]*)?$/i.exec(url);
    if (!m || m[1].length > 253 || !/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(m[1])) return '';
    return url;
  }
  function date(value) {
    var v = clean(value,10);
    if (!/^20\d\d-\d\d-\d\d$/.test(v)) return '';
    var d = new Date(v+'T00:00:00Z');
    return Number.isFinite(d.getTime()) && d.toISOString().slice(0,10) === v ? v : '';
  }
  function classify(p, dataset) {
    var kind = p.submissionKind;
    if (kind === 'event-url') {
      var only = eventLink(p.eventUrl);
      return only ? {kind:kind,country:'',city:'',name:'',profile:'',eventSource:only} : null;
    }
    if (!dataset.countries.some(function (c) {return c[0] === p.country;})) return null;
    var row;
    if (kind === 'existing' || kind === 'event' && p.useExisting === 'yes') {
      row = dataset.orgs.find(function (o) {return o[0] === p.country && o[3] === p.organization;});
      if (!row || (row[1] ? 'city:'+row[1] : 'unlisted') !== p.orgCity) return null;
    }
    if (kind === 'existing') return {kind:kind,country:row[0],city:row[1],name:row[2],profile:HOST+'/'+row[3]};
    var city = clean(p.newCity,100);
    if (kind === 'event') {
      var name = clean(p.eventName,150), venue = clean(p.eventVenue,200), start = date(p.eventDate);
      var time = clean(p.eventTime,5), source = p.eventUrl ? eventLink(p.eventUrl) : '';
      var eventCity = clean(p.eventCity,100);
      if (!name || !venue || !start || !eventCity || (p.eventTime && !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(time)) ||
          (p.eventUrl && !source)) return null;
      return {kind:kind,country:p.country,city:eventCity,name:name,profile:row?HOST+'/'+row[3]:'',
        eventDate:start,eventTime:time,eventVenue:venue,eventSource:source};
    }
    var name = clean(p.newName,150);
    if (kind !== 'new' || !city || !name) return null;
    return {kind:kind,country:p.country,city:city,name:name,profile:''};
  }
  function scriptJSON(value) {
    return JSON.stringify(value).replace(/[<>&\u2028\u2029]/g,function (c) {
      return '\\u'+c.charCodeAt(0).toString(16).padStart(4,'0');
    });
  }
  return {parse:parse,classify:classify,scriptJSON:scriptJSON};
}());


function dorPickerClient_(data) {
  var $ = function (id) {return document.getElementById(id);};
  var kind=$('submissionKind'),country=$('country'),city=$('orgCity'),org=$('organization'),use=$('useExisting');
  function option(value,label) {var o=document.createElement('option');o.value=value;o.textContent=label;return o;}
  function fill(el,list,label,selected) {
    el.replaceChildren(option('',label));
    list.forEach(function (row) {el.append(option(row[0],row[1]));});
    if (list.some(function (row) {return row[0]===selected;})) el.value=selected;
  }
  function field(el,enabled,required) {el.disabled=!enabled;el.required=enabled&&required;}
  var sort = function (a,b) {return a[1].localeCompare(b[1],'hu');};
  function render() {
    var existing=kind.value==='existing', newOrg=kind.value==='new', event=kind.value==='event', linkOnly=kind.value==='event-url';
    var prior=country.value, priorCity=city.value, priorOrg=org.value;
    var allCountries=new Set(data.orgs.map(function (r) {return r[0];}));
    fill(country,data.countries.filter(function (c) {return !existing || allCountries.has(c[0]);}).sort(sort),'Válassz országot',prior);
    var local=data.orgs.filter(function (r) {return r[0]===country.value;});
    if (!local.length) use.checked=false;
    var byOrg=existing || (event && use.checked);
    var cities=Array.from(new Set(local.map(function (r) {return r[1];}))).map(function (v) {return [v ? 'city:'+v : 'unlisted',v||'Város nélkül / országos'];}).sort(sort);
    fill(city,cities,'Válassz várost',priorCity);
    var selected=city.value==='unlisted'?'':city.value.slice(5);
    fill(org,local.filter(function (r) {return city.value && r[1]===selected;}).map(function (r) {return [r[3],r[2]];}).sort(sort),'Válassz szervezetet',priorOrg);
    $('countryFields').hidden=linkOnly;
    $('eventOrgFields').hidden=!(event&&local.length);
    $('existingFields').hidden=!byOrg; $('newFields').hidden=!newOrg;
    $('eventFields').hidden=!event; $('linkFields').hidden=!(event||linkOnly); $('detailsFields').hidden=linkOnly;
    field(country,!linkOnly,true); field(use,event&&local.length,false); field(city,byOrg,true); field(org,byOrg,true);
    [$('newCity'),$('newName')].forEach(function (el) {field(el,newOrg,true);});
    ['eventName','eventCity','eventVenue','eventDate'].forEach(function (id) {field($(id),event,true);});
    field($('eventTime'),event,false); field($('eventUrl'),event||linkOnly,linkOnly); field($('details'),!linkOnly,existing||newOrg);
    $('details').minLength=existing||newOrg?10:0;
    $('detailsLabel').textContent=event?'További tudnivalók (nem kötelező)':'Mit javasolsz? Ha van, adj meg nyilvános forrást is.';
    $('linkLabel').textContent=linkOnly?'Nyilvános eseménylink':'Nyilvános eseménylink (nem kötelező)';
    $('submitRequest').disabled=!(linkOnly||(country.value&&(!byOrg||org.value)));
    $('pickerStatus').textContent=byOrg&&country.value&&city.value?((org.options.length-1)+' szervezet a listán.'):
      (existing?'Ha nincs a listán a szervezet, válaszd az új szervezet ajánlását vagy írj közvetlenül e-mailt.':'');
  }
  [kind,country,city,org,use].forEach(function (el) {el.addEventListener('change',render);});
  render();
}
(async function () {
  const $=id=>document.getElementById(id);
  const modes={
    existing:{title:'Meglévő szervezet adatlapjának javítása',desc:'Válaszd ki az országot, a várost és a szervezetet, majd írd le, mi változott.',fields:['Ország és város','Szervezet neve és DÖR-adatlapja','Mi változott?','Hivatalos forrás']},
    new:{title:'Új szervezet ajánlása',desc:'Add meg, hol működik, hogy hívják és mivel foglalkozik a szervezet.',fields:['Ország és város','Szervezet neve','Mivel foglalkozik?','Hivatalos weboldal vagy nyilvános forrás']},
    event:{title:'Esemény beküldése részletekkel',desc:'Adj meg időpontot és helyszínt. Az eseményt egy már szereplő szervezethez is kapcsolhatod.',fields:['Ország és város','Esemény neve','Szervező','Időpont és helyszín','Hivatalos eseménylink']},
    'event-url':{title:'Csak egy eseménylink beküldése',desc:'Elég az esemény nyilvános linkje. A részleteket a szerkesztők a forrásból ellenőrzik.',fields:['Nyilvános eseménylink']},
  };
  const query=new URLSearchParams(location.search).get('kind');
  let kind=Object.hasOwn(modes,query)?query:'existing';
  const form=$('dor-submit-form'), fields=$('dor-fields'), status=$('dor-form-status');
  const select=$('submissionKind'), protect=$('dor-protection-status'), submit=$('submitRequest');
  let ready=false;
  function showMode(value){
    const mode=modes[value];
    $('dor-kind-title').textContent=mode.title;
    $('dor-kind-description').textContent=mode.desc;
    const body='Jó napot kívánok!\r\n\r\n'+mode.fields.map(k=>k+': ').join('\r\n')+'\r\n';
    $('dor-direct').href='mailto:marketing@kozpontiszovetseg.at?subject='+encodeURIComponent('DÖR – '+mode.title)+'&body='+encodeURIComponent(body);
    document.querySelectorAll('[data-mode]').forEach(a=>{
      if(a.dataset.mode===value)a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    });
  }
  function previewGroup(id,visible){$(id).hidden=!visible;}
  function showDisabledPreview(){
    ready=false;
    fields.disabled=true;
    form.removeAttribute('action');
    select.value=kind;
    showMode(kind);
    previewGroup('countryFields',kind!=='event-url');
    previewGroup('existingFields',kind==='existing');
    previewGroup('eventOrgFields',false);
    previewGroup('newFields',kind==='new');
    previewGroup('eventFields',kind==='event');
    previewGroup('linkFields',kind==='event'||kind==='event-url');
    previewGroup('detailsFields',kind!=='event-url');
    $('linkLabel').textContent=kind==='event'?'Nyilvános eseménylink (nem kötelező)':'Nyilvános eseménylink';
    $('mail-help').hidden=true;
    $('dor-retention').hidden=true;
    submit.hidden=true;
    status.hidden=false;
    form.hidden=false;
  }
  form.addEventListener('submit',event=>{
    if (fields.disabled||!ready||!form.getAttribute('action')){
      event.preventDefault();
      event.stopImmediatePropagation();
      if(!fields.disabled)protect.textContent='Várd meg a robotellenőrzés befejezését, vagy írj közvetlenül e-mailt.';
    }
  });
  showDisabledPreview();
  const reply=await fetch('./release.json',{credentials:'omit'});
  if(!reply.ok) return;
  const cfg=await reply.json();
  if(cfg.enabled!==true||
     !/^https:\/\/script\.google\.com\/macros\/s\/[A-Za-z0-9_-]+\/exec$/.test(cfg.endpoint)||
     !/^[0-9A-Za-z_-]{12,128}$/.test(cfg.sitekey)) return;
  const directory=await fetch('/data/global-search-index.json',{credentials:'omit'});
  if(!directory.ok) return;
  const data=DorDirectory.parse(await directory.json());
  const script=document.createElement('script');
  script.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
  script.async=true;
  const unreachable=()=>{showDisabledPreview();status.textContent='Az ellenőrzött űrlap most nem érhető el. Küldj javaslatot e-mailben.';};
  script.addEventListener('error',unreachable);
  script.addEventListener('load',()=>{
    try {
      if(typeof window.turnstile?.render!=='function')return unreachable();
      const expired=()=>{ready=false;protect.textContent='A robotellenőrzés lejárt. Ismételd meg, vagy küldd el e-mailben.';};
      window.turnstile.render('#dor-protection',{sitekey:cfg.sitekey,action:'dor_submit',
        callback(){if(!fields.disabled){ready=true;protect.textContent='A robotellenőrzés sikerült.';}},
        'expired-callback':expired,'error-callback':expired
      });
      dorPickerClient_(data);
      select.addEventListener('change',()=>{kind=select.value;showMode(kind);});
      form.action=cfg.endpoint;
      fields.disabled=false;
      status.hidden=true;
      $('mail-help').hidden=false;
      $('dor-retention').hidden=false;
      submit.hidden=false;
    } catch {unreachable();}
  });
  document.head.append(script);
})().catch(()=>{ /* The case-specific email route remains available on any setup failure. */ });

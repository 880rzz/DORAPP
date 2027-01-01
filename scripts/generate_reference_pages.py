#!/usr/bin/env python3
import json, html
from collections import Counter
from pathlib import Path
from country_navigation import COUNTRY_MENU_VERSION
from global_profile_schema import PUBLISHER, PUBLISHER_ENTITY
from profile_emphasis import profile_emphasis
from event_time import archived, upcoming
from event_aliases import event_alias_records, write_event_alias_pages
from profile_evidence import austria_canonical, canonical_mirror_graph
from urllib.parse import quote
from encyclopedia import load_registry, render_directory

ROOT=Path(__file__).resolve().parents[1]
BASE="https://www.diaszporaterkep.hu"
ORG=json.loads((ROOT/"data/organizations.json").read_text(encoding="utf-8"))
EDU=json.loads((ROOT/"data/education.json").read_text(encoding="utf-8"))
EV=json.loads((ROOT/"data/events.json").read_text(encoding="utf-8"))
SOURCE_HEALTH=json.loads((ROOT/"data/source-health.json").read_text(encoding="utf-8")) if (ROOT/"data/source-health.json").exists() else {"sources":[]}
EDU_HEALTH=json.loads((ROOT/"data/education-site-health.json").read_text(encoding="utf-8")) if (ROOT/"data/education-site-health.json").exists() else {"sites":[]}
LINK_AUDIT=json.loads((ROOT/"data/link-audit.json").read_text(encoding="utf-8")) if (ROOT/"data/link-audit.json").exists() else {}

GLOBAL_REGISTRY=json.loads((ROOT/"data/global.json").read_text(encoding="utf-8"))
GLOBAL_EVENTS=json.loads((ROOT/"data/global-events.json").read_text(encoding="utf-8"))
COUNTRIES=GLOBAL_REGISTRY["countries"]
GLOBAL_COUNTS=Counter(c["researchStatus"] for c in COUNTRIES)
SEARCH_ITEMS=json.loads((ROOT/"data/global-search-index.json").read_text(encoding="utf-8"))["items"]
SEARCH_PROFILES=[s for s in SEARCH_ITEMS if s["type"]=="organization"]
HEALTH={"territories":len(COUNTRIES),
    "educationRecords":sum(c["counts"]["education"] for c in COUNTRIES),
    "activityRecords":sum(c["counts"]["activities"] for c in COUNTRIES),
    "searchableEducation":sum(s.get("subtype")=="education" for s in SEARCH_PROFILES),
    "searchableOrganizations":sum(s.get("subtype")!="education" for s in SEARCH_PROFILES),
    "researchStatus":{k:GLOBAL_COUNTS[k] for k in ("reviewed","partial","researching","unresearched","verified-zero")},
    "organizationRecords":sum(c["counts"]["organizations"] for c in COUNTRIES),
    "calendarRecords":len(GLOBAL_EVENTS["events"]),
    "calendarCountryCount":len({e["country"] for e in GLOBAL_EVENTS["events"]}),
    "calendarGeneratedAt":GLOBAL_EVENTS["generatedAt"]}
GLOBAL_PATHS={"countryRegistry":"/data/global.json","searchIndex":"/data/global-search-index.json","calendar":"/data/global-events.json","wikipediaDirectory":"/wikipedia/","wikipediaRegistry":"/data/encyclopedia.json"}
PROJECT_NAME="Diaszpóra Ökoszisztéma Rendszer"
PROJECT_ALIASES=["DÖR","DORAPP","Diaszpóra Térkép"]
GLOBAL_NAME="DÖR – Diaszpóra Ökoszisztéma Rendszer | Magyar diaszpóra világtérkép és programnaptár"
GLOBAL_DESC="A Diaszpóra Ökoszisztéma Rendszer (DÖR) forrásalapú világtérkép, magyar közösségi címtár és programnaptár. A nyilvántartott területek és a kutatás tényleges lefedettsége külön érték."
ORG_DIR=ROOT/"szervezetek"
EVENT_DIR=ROOT/"esemenyek"
STATE_DIR=ROOT/"tartomanyok"
CATEGORY_DIR=ROOT/"kategoriak"
for d in (EVENT_DIR,STATE_DIR,CATEGORY_DIR): d.mkdir(exist_ok=True)
for directory in (STATE_DIR,CATEGORY_DIR):
    for path in directory.glob("*.html"):
        path.unlink()

states={x["id"]:x for x in ORG.get("states",[])}
orgs=ORG.get("organizations",[])
host_institutions=[x for x in orgs if x.get("entityClass")=="host-institution"]
activities=[x for x in orgs if x.get("entityClass")=="activity"]
hungarian_entities=[x for x in orgs if x.get("entityClass")!="host-institution"]
community_entities=[x for x in orgs if x.get("entityClass") not in ("host-institution","activity")]
org_by_id={x["id"]:x for x in orgs}
education=EDU.get("institutions",[])
events=EV.get("events",[])
categories=ORG.get("categoryDefinitions",[])
DATA_MODIFIED=max(str(x or "")[:10] for x in (ORG.get("updated"),EDU.get("updated"),EV.get("updated")) if x)

all_event_ids={event["id"] for event in [*events,*EV.get("archive",[])]}
expected_event_files={f"{ident}.html" for ident in all_event_ids | set(event_alias_records("at",all_event_ids))}
for path in EVENT_DIR.glob("*.html"):
    if path.name not in expected_event_files:
        path.unlink()

CREATOR={
  "@type":"Organization","@id":BASE+"/#creator",
  "name":"Bécsi Magyar Iskola – Be Smart Kids Club",
  "url":BASE+"/impresszum.html#keszito"
}

def esc(v): return html.escape(str(v or ""),quote=True)
def jsonld(data): return json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")
def footer(prefix="../", worldwide=False):
    name=f"DÖR – {PROJECT_NAME}" if worldwide else "Magyar Programok Ausztriában"
    summary="Forrásalapú világtérkép, szervezetjegyzék és programnaptár." if worldwide else "Forrásalapú címtár, oktatási adatbázis és programnaptár egész Ausztriából."
    return f'''<footer><div class="wrap footer-grid">
    <div{' data-footer-project' if worldwide else ''}><b>{esc(name)}</b><p>{esc(summary)}</p></div>
    <div><a href="{prefix}forrasok.html">Módszertan és források</a><br><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div>
    <div>A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:dor@ukkv.at">dor@ukkv.at</a></div>
    </div></footer>'''

def shell(title,description,canonical,body,schema,prefix="../",worldwide=False):
    home=prefix or "./"
    locale="hu" if worldwide else "hu-AT"
    brand="DORAPP" if worldwide else "Magyar Programok Ausztriában"
    mark="HU" if worldwide else "AT×HU"
    return f'''<!doctype html><html lang="{locale}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" href="https://www.diaszporaterkep.hu/favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(title)}</title><meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:alt" content="DORAPP – Magyar diaszpóra-térkép"><meta name="twitter:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(description)}">
<link rel="stylesheet" href="{prefix}styles.css"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}">
<script type="application/ld+json">{jsonld(schema)}</script></head><body>
<a class="skip" href="#main">Ugrás a tartalomhoz</a>
<header class="topbar"><div class="wrap navrow"><a class="brand" href="{home}"><span class="mark">{mark}</span><span>{brand}</span></a><nav><a href="{home}#vilag">Térkép</a><a href="{home}#szervezetek">Közösségek</a><a href="{home}countries/at/#oktatas">Oktatás</a><a href="{home}#programnaptar">Programok</a></nav></div></header>
<main id="main">{body}</main>{footer(prefix,worldwide)}<script src="{prefix}ui.js?v={COUNTRY_MENU_VERSION}-ukkv-contact" defer></script></body></html>'''

def place_schema(e):
    addr=e.get("address")
    venue=e.get("venue")
    city=e.get("city")
    if not (addr or venue or city): return None
    address={"@type":"PostalAddress","addressCountry":"AT"}
    if addr: address["streetAddress"]=addr
    if city: address["addressLocality"]=city
    return {"@type":"Place","name":venue or city or addr,"address":address}

def offer_schema(e):
    if not (e.get("registrationUrl") or e.get("price") is not None): return None
    x={"@type":"Offer"}
    if e.get("registrationUrl"): x["url"]=e["registrationUrl"]
    if e.get("price") is not None: x["price"]=str(e["price"])
    if e.get("priceCurrency"): x["priceCurrency"]=e["priceCurrency"]
    if e.get("availability"): x["availability"]=e["availability"]
    return x

for e in [*events,*EV.get("archive",[])]:
    oid=e.get("organizationId")
    org=org_by_id.get(oid,{})
    url=austria_canonical("events", e)
    location=place_schema(e)
    schema_event={
      "@type":"Event","@id":url+"#event","name":e.get("name"),"startDate":e.get("startDate"),
      "url":url,"description":e.get("description") or f'{e.get("name")} – {org.get("name") or e.get("organizer") or "magyar közösségi program"}',
      "inLanguage":"hu-AT",
      "organizer":{"@type":"Organization","name":org.get("name") or e.get("organizer"),**({"url":austria_canonical("organizations", org)} if org else {})}
    }
    if e.get("endDate"): schema_event["endDate"]=e["endDate"]
    if location: schema_event["location"]=location
    if e.get("eventStatus"): schema_event["eventStatus"]=e["eventStatus"]
    if e.get("attendanceMode"): schema_event["eventAttendanceMode"]=e["attendanceMode"]
    if e.get("image"): schema_event["image"]=[e["image"]]
    if e.get("performers"): schema_event["performer"]=[{"@type":"Person","name":x} for x in e["performers"]]
    offer=offer_schema(e)
    if offer: schema_event["offers"]=offer
    schema={"@context":"https://schema.org","@graph":[
      {"@type":"WebPage","@id":url+"#page","url":url,"name":e.get("name"),"inLanguage":"hu-AT","mainEntity":{"@id":url+"#event"},"isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":BASE+"/#publisher"},**({"dateModified":str(e.get("verifiedAt"))[:10]} if e.get("verifiedAt") else {})},
      schema_event,
      PUBLISHER,
      {"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Magyar Programok Ausztriában","item":BASE+"/"},
        {"@type":"ListItem","position":2,"name":"Programok","item":BASE+"/#programnaptar"},
        {"@type":"ListItem","position":3,"name":e.get("name"),"item":url}
      ]}
    ]}
    schema=canonical_mirror_graph(ROOT, url, schema)
    details=[]
    if archived(e.get("startDate"), e.get("endDate")):
        details.append('<p><strong>Archív program:</strong> ez az esemény már elmúlt.</p>')
    if e.get("startDate"): details.append(f'<p><strong>Kezdés:</strong> {esc(e.get("startDate"))}</p>')
    if e.get("endDate"): details.append(f'<p><strong>Vége:</strong> {esc(e.get("endDate"))}</p>')
    if e.get("venue") or e.get("address"): details.append(f'<p><strong>Helyszín:</strong> {esc(" · ".join(x for x in [e.get("venue"),e.get("address")] if x))}</p>')
    if e.get("description"): details.append(f'<p>{profile_emphasis(e.get("description"), e)}</p>')
    if e.get("performers"): details.append(f'<p><strong>Fellépők / közreműködők:</strong> {esc(", ".join(e.get("performers")))}</p>')
    if e.get("price") is not None: details.append(f'<p><strong>Ár:</strong> {esc(e.get("price"))} {esc(e.get("priceCurrency") or "")}</p>')
    links=[]
    if e.get("registrationUrl"): links.append(f'<a class="btn primary" href="{esc(e.get("registrationUrl"))}" target="_blank" rel="noopener external">Regisztráció / jegy</a>')
    if e.get("editorialSourceUrl"): links.append(f'<a class="btn" href="{esc(e["editorialSourceUrl"])}" target="_blank" rel="noopener external">Kiegészítő forrás</a>')
    if e.get("sourceUrl"): links.append(f'<a class="btn" href="{esc(e.get("sourceUrl"))}" target="_blank" rel="noopener external">Programforrás</a>')
    if oid: links.append(f'<a class="btn" href="../szervezetek/{esc(oid)}.html">Szervező profilja →</a>')
    body=f'''<section class="hero"><div class="wrap"><div class="eyebrow">Program · {esc(states.get(e.get("state"),{}).get("name") or e.get("state"))}</div><h1>{esc(e.get("name"))}</h1><p class="lead">{esc(org.get("name") or e.get("organizer") or "")}</p><div class="hero-actions">{"".join(links)}</div></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Programinformáció</h2></div><div>{"".join(details)}</div></div></section>'''
    title_places = [e.get("name"), e.get("city"), str(e.get("startDate") or "")[:10]]
    event_title = " · ".join(str(part) for part in title_places if part) + " | Magyar program Ausztriában"
    (EVENT_DIR/f'{e["id"]}.html').write_text(shell(event_title,schema_event["description"],url,body,schema),encoding="utf-8")

write_event_alias_pages(EVENT_DIR,"at",all_event_ids)

for sid,s in states.items():
    s_org=[o for o in orgs if o.get("state")==sid]
    s_edu=[x for x in education if x.get("state")==sid]
    s_ev=[e for e in events if e.get("state")==sid and upcoming(e.get("startDate"), e.get("endDate"))]
    url=f"{BASE}/tartomanyok/{sid}.html"
    desc=f'{s["name"]} magyar szervezetei, oktatási lehetőségei és ellenőrzött programjai egy forrásalapú címtárban.'
    items=[]
    pos=1
    for o in s_org:
        items.append({"@type":"ListItem","position":pos,"url":f'{BASE}/szervezetek/{quote(o["id"])}.html',"name":o["name"]});pos+=1
    schema={"@context":"https://schema.org","@graph":[
      {"@type":"CollectionPage","@id":url+"#page","url":url,"name":f'{s["name"]} magyar közösségei és programjai',"description":desc,"inLanguage":"hu-AT","isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":BASE+"/#publisher"},"mainEntity":{"@id":url+"#list"}},
      {"@type":"ItemList","@id":url+"#list","numberOfItems":len(items),"itemListElement":items},
      PUBLISHER,
      {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Magyar Programok Ausztriában","item":BASE+"/"},{"@type":"ListItem","position":2,"name":s["name"],"item":url}]}
    ]}
    cards="".join(f'<article class="card"><div class="meta">{esc(o.get("city"))} · {esc(o.get("type"))}</div><h3><a href="../szervezetek/{esc(o["id"])}.html">{esc(o["name"])}</a></h3><p>{esc(o.get("intro"))}</p></article>' for o in s_org)
    body=f'''<section class="hero"><div class="wrap"><div class="eyebrow">Tartományi tudásoldal</div><h1>{esc(s["name"])}</h1><p class="lead">{esc(desc)}</p></div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>{len(s_org)} közösség · {len(s_edu)} oktatási hely · {len(s_ev)} aktuális program</h2><p>Az itt szereplő rekordok forrásai a profiloldalakon külön ellenőrizhetők.</p></div></div><div class="cards">{cards}</div></div></section>'''
    (STATE_DIR/f"{sid}.html").write_text(shell(f'{s["name"]} magyar közösségei, iskolái és programjai',desc,url,body,schema),encoding="utf-8")

for c in categories:
    cid=c["id"]; label=c["label"]
    selected=[o for o in orgs if cid in (o.get("categories") or [])]
    url=f"{BASE}/kategoriak/{cid}.html"
    desc=f'{label} kategóriába tartozó ausztriai magyar szervezetek és közösségek ellenőrzött forrásokkal.'
    items=[{"@type":"ListItem","position":i+1,"url":f'{BASE}/szervezetek/{quote(o["id"])}.html',"name":o["name"]} for i,o in enumerate(selected)]
    schema={"@context":"https://schema.org","@graph":[
      {"@type":"CollectionPage","@id":url+"#page","url":url,"name":f'{label} – ausztriai magyar közösségek',"description":desc,"inLanguage":"hu-AT","isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":BASE+"/#publisher"},"mainEntity":{"@id":url+"#list"}},
      {"@type":"ItemList","@id":url+"#list","numberOfItems":len(items),"itemListElement":items},PUBLISHER,
      {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Magyar Programok Ausztriában","item":BASE+"/"},{"@type":"ListItem","position":2,"name":label,"item":url}]}
    ]}
    cards="".join(f'<article class="card"><div class="meta">{esc(states.get(o.get("state"),{}).get("name"))} · {esc(o.get("city"))}</div><h3><a href="../szervezetek/{esc(o["id"])}.html">{esc(o["name"])}</a></h3><p>{esc(o.get("intro"))}</p></article>' for o in selected)
    body=f'''<section class="hero"><div class="wrap"><div class="eyebrow">Tematikus tudásoldal</div><h1>{esc(label)}</h1><p class="lead">{esc(desc)}</p></div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>{len(selected)} közösség</h2><p>Nem kulcsszóhalmozás: csak a címtárban ténylegesen ebbe a kategóriába sorolt szervezetek jelennek meg.</p></div></div><div class="cards">{cards}</div></div></section>'''
    (CATEGORY_DIR/f"{cid}.html").write_text(shell(f'{label} | Ausztriai magyar közösségek',desc,url,body,schema),encoding="utf-8")

entity={
 "@context":"https://schema.org",
 "@graph":[
   {"@type":"WebSite","@id":BASE+"/#website","name":PROJECT_NAME,"alternateName":PROJECT_ALIASES,"url":BASE+"/","inLanguage":"hu","publisher":{"@id":BASE+"/#publisher"},"creator":{"@id":BASE+"/#creator"}},
   PUBLISHER_ENTITY,
   CREATOR,
   {"@type":"Dataset","@id":BASE+"/#global-dataset","name":"DORAPP – globális magyar közösségi címtár","description":GLOBAL_DESC,
    "url":BASE+"/","inLanguage":"hu","creator":{"@id":BASE+"/#creator"},"publisher":{"@id":BASE+"/#publisher"},
    "distribution":[{"@type":"DataDownload","encodingFormat":"application/json","contentUrl":BASE+path} for path in GLOBAL_PATHS.values() if path.endswith(".json")]},
   {"@type":"Dataset","@id":BASE+"/#dataset","name":"Ausztriai magyar közösségek, oktatás, programok és magyar szolgáltatást nyújtó intézmények","description":"Forrásalapú országos adatbázis az Ausztriában működő magyar közösségekről, oktatási helyekről, nyilvános eseményekről és külön jelölt osztrák fogadóintézményekről, amelyek igazolt magyar szolgáltatást vagy gyűjteményt kínálnak.","url":BASE+"/","inLanguage":"hu-AT","creator":{"@id":BASE+"/#creator"},"dateModified":DATA_MODIFIED,"spatialCoverage":{"@type":"Country","name":"Austria"},"keywords":["ausztriai magyarok","magyar szervezetek Ausztriában","magyar programok Ausztriában","magyar oktatás Ausztriában","diaszpóra"],
    "distribution":[
      {"@type":"DataDownload","encodingFormat":"application/json","contentUrl":BASE+"/data/organizations.json"},
      {"@type":"DataDownload","encodingFormat":"application/json","contentUrl":BASE+"/data/education.json"},
      {"@type":"DataDownload","encodingFormat":"application/json","contentUrl":BASE+"/data/events.json"},
      {"@type":"DataDownload","encodingFormat":"application/json","contentUrl":BASE+"/data/articles.json"}
    ]}
 ]}
(ROOT/"entity.jsonld").write_text(json.dumps(entity,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

ai_entry={
 "name":GLOBAL_NAME,
 "projectName":PROJECT_NAME,
 "alternateNames":PROJECT_ALIASES,
 "canonical":BASE+"/",
 "language":"hu",
 "publisher":{"name":PUBLISHER["name"],"url":PUBLISHER["url"],"entityId":PUBLISHER_ENTITY["sameAs"],"email":PUBLISHER["email"],"organizationStatus":"in-formation"},
 "editorialContact":{"email":PUBLISHER["email"],"submissionGuide":BASE+"/bekuldes/"},
 "creator":{"name":CREATOR["name"],"url":CREATOR["url"]},
 "legalNotice":BASE+"/impresszum.html","privacyNotice":BASE+"/impresszum.html#adatvedelem",
 "relatedResources":{"viennaFamilyPrograms":{"url":"https://programvalaszto.magyariskola.at/","scope":"Bécsi magyar gyerekprogramok, foglalkozások és magyar nyelvi oktatás; külön helyi programválasztó, nem a globális DORAPP-adatbázis."}},
 "purpose":GLOBAL_DESC,
 "globalCoverage":HEALTH,
 "globalData":{key:BASE+path for key,path in GLOBAL_PATHS.items()},
 "compatibilityScope":{"updated":"Austria","counts":"Austria","canonicalData":"Austria-specific where organization, education, event and article feeds are concerned"},
 "updated":{"organizations":ORG.get("updated"),"education":EDU.get("updated"),"events":EV.get("updated")},
 "counts":{"entities":len(orgs),"hungarianEntities":len(hungarian_entities),"communityEntities":len(community_entities),"activities":len(activities),"hostInstitutions":len(host_institutions),"organizations":len(orgs),"education":len(education),"events":len(events),"states":len(states),"categories":len(categories)},
 "canonicalData":{
   "organizations":BASE+"/data/organizations.json","education":BASE+"/data/education.json","events":BASE+"/data/events.json","articles":BASE+"/data/articles.json",
   "entityGraph":BASE+"/entity.jsonld","methodology":BASE+"/forrasok.html","dataQuality":BASE+"/adatminoseg.html","llms":BASE+"/llms.txt","aiTrust":BASE+"/ai.txt","sitemap":BASE+"/sitemap.xml"
 },
 "citationPolicy":"Az adatlap canonical URL-jét és a hozzá rendelt forrást idézd. Az osztrák kompatibilitási másolat önmagában nem új rekord. A kutatás alatt álló terület nem üres, és az áttekintett nem jelent teljes népszámlálást."
}
(ROOT/"ai-entry.json").write_text(json.dumps(ai_entry,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def status_counts(rows):
    out={}
    for r in rows:
        k=r.get("status") or "unknown"
        out[k]=out.get(k,0)+1
    return out

def status_label(value):
    return {
      "ok":"rendben","ok-events":"eseményt talált","ok-no-structured-event":"elérhető, nincs új strukturált esemény",
      "partial":"részleges beolvasás", "parser-gap":"nem támogatott formátum",
      "configuration-error":"ellenőrizendő forrásbeállítás", "network-error":"hálózati hiba","no-website":"nincs külön honlap","reachable-no-relevant-keywords":"elérhető, a kulcsszó nem található",
      "relevant-content-found":"igazolt tartalom","site-blocked":"a forrás blokkolta az ellenőrzést","tls-error":"titkosítási hiba",
      "timeout":"időtúllépés","rate-limited":"lekérési korlátozás","not-found":"nem található"
    }.get(value,value.replace("-"," "))

event_health=status_counts(SOURCE_HEALTH.get("sources",[]))
edu_health=status_counts(EDU_HEALTH.get("sites",[]))
coverage_path=ROOT/"data/countries/event-source-coverage.json"
coverage=json.loads(coverage_path.read_text(encoding="utf-8")) if coverage_path.exists() else {}
calendar=json.loads((ROOT/"data/global-events.json").read_text(encoding="utf-8"))
non_at_ingest=[]
for report_file in (ROOT/"data/countries").glob("*/event-source-health.json"):
    report_data=json.loads(report_file.read_text(encoding="utf-8"))
    non_at_ingest.extend((report_data.get("updated"), row) for row in report_data.get("sources", []))
ingest_counts=status_counts([r for _,r in non_at_ingest])
ingest_attempted=len(non_at_ingest)
ingest_ok=sum(ingest_counts.get(k, 0) for k in ("ok-events","ok-no-structured-event"))
ingest_dates=[t for t,_ in non_at_ingest if t]
at_with_events=sum(1 for row in SOURCE_HEALTH.get("sources", []) if row.get("eventsFound", 0) > 0)
non_at_with_events=sum(1 for _, row in non_at_ingest if row.get("eventsFound", 0) > 0)
budget_rows=[row for row in SOURCE_HEALTH.get("sources", []) if "detailCandidatesFound" in row]
budget_rows.extend(row for _, row in non_at_ingest if "detailCandidatesFound" in row)
budget_sources=sum(1 for row in budget_rows if (row.get("detailIssues") or {}).get("detail-budget", 0))
budget_summary=(
    f"A részletoldal-korlát {budget_sources} forrást érintett {len(budget_rows)} ehhez a méréshez naplózott forrásból."
    if budget_rows else "A részletoldal-korlátról az új forrásnaplók elkészülte után lesz adat."
)

def number(n): return esc(n) if isinstance(n,int) and not isinstance(n,bool) else "nincs adat"
quality_url=BASE+"/adatminoseg.html"
quality_desc="Melyik országban találsz magyar iskolát vagy közösséget a DÖR térképén? Itt láthatod az adatlapok számát, a források ellenőrzését és a javítás módját."
def country_label(c):
    return c["name"].get("hu") or c["name"]["en"]
listed_countries=sorted((c for c in COUNTRIES if c["counts"]["entities"] or c["counts"]["education"]),key=lambda c:country_label(c).casefold())
directory_links="".join(f'<li><a href="/{esc(c["route"])}">{esc(country_label(c))}</a> · {c["counts"]["organizations"]} szervezet, {c["counts"]["activities"]} foglalkozás, {c["counts"]["education"]} oktatási adatlap</li>' for c in listed_countries)
quality_schema={"@context":"https://schema.org","@graph":[
  {"@type":"WebPage","@id":quality_url+"#page","url":quality_url,"name":"DORAPP adatminőség és transzparencia","description":quality_desc,"inLanguage":"hu","isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":BASE+"/#publisher"}},
  {"@type":"DataCatalog","@id":quality_url+"#catalog","name":"DORAPP – globális és ausztriai magyar közösségi adatok","url":BASE+"/","description":quality_desc,"provider":{"@id":BASE+"/#publisher"},"dataset":[{"@id":BASE+"/#global-dataset"},{"@id":BASE+"/#dataset"}],"dateModified":DATA_MODIFIED},
  PUBLISHER
]}
event_rows="".join(f'<li><strong>{esc(status_label(k))}</strong>: {v}</li>' for k,v in sorted(event_health.items()))
edu_rows="".join(f'<li><strong>{esc(status_label(k))}</strong>: {v}</li>' for k,v in sorted(edu_health.items()))
link_counts=LINK_AUDIT.get("externalStatusCounts",{})
link_rows="".join(f'<li><strong>{esc(status_label(k))}</strong>: {v}</li>' for k,v in sorted(link_counts.items())) or '<li>A teljes külső linkaudit még nem futott le.</li>'
quality_body=f'''<section class="hero"><div class="wrap"><div class="eyebrow">Átlátható adatkezelés</div><h1>Adatminőség és frissesség</h1><p class="lead">{esc(quality_desc)}</p></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Mit találok meg a keresőben?</h2></div><div>
<p>A <a href="/">DÖR keresője</a> {HEALTH["searchableOrganizations"]} szervezeti és {HEALTH["searchableEducation"]} oktatási adatlapot mutat. Egy ország kutatása közben is bekerülhet a keresőbe egy forrásokkal alátámasztott adatlap. Az oktatási adatok között iskolák mellett tanfolyamok is vannak.</p>
<p>A teljes címtárban {HEALTH["educationRecords"]} oktatási adatlap és {HEALTH["activityRecords"]} külön nyilvántartott rendszeres foglalkozás szerepel. Egy iskola és a fenntartója külön oldalt kaphat. A darabszámok összege így több lehet a közösségek számánál.</p>
<h3>Hogyan jelezhetem, ha hiányzik vagy hibás egy adat?</h3>
<p>Az <a href="/bekuldes/">adatbeküldő lapon</a> add meg az érintett közösség nevét és a nyilvános forrást. Az elkészült levelet a saját leveleződben küldheted el. A szerkesztőség ellenőrzi a javaslatot.</p>
<details id="orszaglista"><summary>Országok és területek, ahol már van adatlap ({len(listed_countries)})</summary><ul class="source-list">{directory_links}</ul></details></div></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Globális lefedettség</h2></div><div>
<p><strong>{HEALTH["territories"]}</strong> nyilvántartott ISO-ország és terület · <strong>{HEALTH["organizationRecords"]}</strong> szervezeti rekord</p>
<ul class="source-list"><li><strong>{GLOBAL_COUNTS["reviewed"]}</strong> áttekintett</li><li><strong>{GLOBAL_COUNTS["researching"]}</strong> kutatás alatt</li><li><strong>{GLOBAL_COUNTS["partial"]}</strong> részleges</li><li><strong>{GLOBAL_COUNTS["unresearched"]}</strong> még nem kutatott</li><li><strong>{GLOBAL_COUNTS["verified-zero"]}</strong> dokumentáltan nincs igazolt találat</li></ul>
<p>Az ISO-lefedettség nem egyenlő a közösségek feltérképezésével. Az áttekintés meghatározott forrásokra és régiókra vonatkozik. A szervezeti rekordszám nem tartalmazza a rendszeres foglalkozások önálló rekordjait, és nem a világszerte működő magyar szervezetek teljes száma.</p>
<p><strong>{HEALTH["calendarRecords"]}</strong> program a legutóbbi globális naptárépítésben, <strong>{HEALTH["calendarCountryCount"]}</strong> országból. Frissítve: {esc(HEALTH["calendarGeneratedAt"])}.</p>
<p><a href="data/global.json">Országnyilvántartás (JSON) →</a> · <a href="data/global-events.json">Globális naptár (JSON) →</a></p>
</div></div></section>
<section class="section muted"><div class="wrap trust-grid"><div><h2>Ausztria részletesen</h2></div><div><p><strong>{len(orgs)}</strong> nyilvántartott közösség és intézmény<br><strong>{len(hungarian_entities)}</strong> magyar közösségi és foglalkozásrekord<br><strong>{len(community_entities)}</strong> közösség vagy programszervező<br><strong>{len(activities)}</strong> rendszeres közösségi program<br><strong>{len(host_institutions)}</strong> osztrák intézmény igazolt magyar szolgáltatással<br><strong>{len(education)}</strong> oktatási lehetőség<br><strong>{len(events)}</strong> forrással rendelkező program<br><strong>{len(states)}</strong> osztrák tartomány</p><p>Szervezeti adat frissítve: {esc(ORG.get("updated"))}<br>Oktatási adat frissítve: {esc(EDU.get("updated"))}<br>Eseményadat frissítve: {esc(EV.get("updated"))}</p></div></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Eseményfrissítés: három külön mérés</h2></div><div>
<p><strong>1. Elérhetőség:</strong> {number(coverage.get("uniqueUrlsReachable"))} elért cím / {number(coverage.get("uniqueUrlsAttempted"))} megpróbált cím; {number(coverage.get("organizationsWithoutSourceOnRecord"))} szervezethez nincs rögzített eseményforrás. Mérési idő: {esc(coverage.get("checkedAt") or "nincs adat")}. <a href="data/countries/event-source-coverage.json">Forrásnapló</a>.</p>
<p><strong>2. Automatikus beolvasás:</strong> Ausztriában {len(SOURCE_HEALTH.get("sources", []))} forráspróba, ebből {at_with_events} adott feldolgozható közelgő eseményt, {event_health.get("partial",0)} részleges volt. Ausztrián kívül {ingest_ok} technikailag lefutott beolvasás / {ingest_attempted} naplózott forráspróba; {non_at_with_events} adott eseményt, {ingest_counts.get("partial",0)} részleges volt. Részleges beolvasáskor a sikeresen feldolgozott eseményeket megtartjuk, de egyes részletoldalak nem voltak beolvashatók, vagy a forrás terhelését védő korlát miatt kimaradtak. {budget_summary} A naplók legutóbbi időpontja: {esc(max(ingest_dates,default="nincs adat"))}. Az összesítés eltérő frissítési időpontú jelentéseket tartalmazhat.</p>
<p><strong>3. Naptárállomány:</strong> {number(calendar.get("count"))} közelgő program a legutóbbi generáláskor, {esc(calendar.get("generatedAt") or "nincs adat")}. Ez állományadat, nem az újonnan felvett események száma vagy bizonyíték arra, hogy minden beolvasott találat megjelent.</p>
</div></div></section>
<section class="section muted"><div class="wrap trust-grid"><div><h2>Ausztriai eseményforrások</h2></div><div><ul class="source-list">{event_rows}</ul><p>A technikai hiba nem jelenti automatikusan azt, hogy a forrás vagy a szervezet megszűnt. 403/429, TLS-, DNS- és timeout-hibát külön technikai állapotként kezelünk.</p></div></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Ausztriai oktatási webaudit</h2></div><div><ul class="source-list">{edu_rows}</ul><p>A saját honlapon nem talált kulcsszó nem írja felül az intézményi, hatósági vagy közszolgálati forrásból igazolt magyar oktatást.</p></div></div></section>
<section class="section muted"><div class="wrap trust-grid"><div><h2>Hivatkozások állapota</h2></div><div><p><strong>{LINK_AUDIT.get("internalLinksChecked",0)}</strong> belső hivatkozás ellenőrizve · <strong>{len(LINK_AUDIT.get("internalErrors",[]))}</strong> belső hiba</p><ul class="source-list">{link_rows}</ul><p>A külső oldal technikai hibája ellenőrzendő tétel, nem bizonyíték a szervezet megszűnésére.</p></div></div></section>
<section class="section"><div class="wrap trust-grid"><div><h2>Szerkesztési elv</h2></div><div><p>Hiányzó történeti, tagsági, kapcsolati vagy eseményadatot nem találunk ki. A szervezeti adatlapokat szerkesztői ellenőrzéssel, nyilvános források alapján bővítjük. Az automatikus esemény- és sajtókeresés nem írhatja felül az ellenőrzött adatokat. Az osztrák fogadóintézmény külön jelölést kap: ez azt jelenti, hogy az intézmény igazolt magyar szolgáltatást, gyűjteményt vagy képzést kínál, nem pedig azt, hogy magyar szervezet.</p><p><a href="forrasok.html">Teljes módszertan →</a><br><a href="mailto:dor@ukkv.at">Hibajelentés / korrekció →</a></p></div></div></section>'''
(ROOT/"adatminoseg.html").write_text(shell("DORAPP adatminőség és transzparencia",quality_desc,quality_url,quality_body,quality_schema,prefix="",worldwide=True),encoding="utf-8")

print(f"events={len(events)} states={len(states)} categories={len(categories)} entity=1 ai_entry=1 quality=1")

render_directory(load_registry())

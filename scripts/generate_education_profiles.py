#!/usr/bin/env python3
import json,html
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode
from pathlib import Path
from country_navigation import COUNTRY_MENU_VERSION
from profile_emphasis import profile_emphasis
from profile_evidence import austria_canonical, primary_entity_id, canonical_mirror_graph

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"oktatas"
DATA=ROOT/"data/education.json"
ORG=ROOT/"data/organizations.json"
HEALTH=ROOT/"data/education-site-health.json"
BASE_URL="https://www.diaszporaterkep.hu"
OUT.mkdir(exist_ok=True)

ed=json.loads(DATA.read_text(encoding="utf-8"))
org=json.loads(ORG.read_text(encoding="utf-8"))
health=json.loads(HEALTH.read_text(encoding="utf-8")) if HEALTH.exists() else {"sites":[]}
states={s["id"]:s["name"] for s in org.get("states",[])}
health_by_id={x["id"]:x for x in health.get("sites",[])}
EDU_UPDATED=str(ed.get("updated") or "")[:10]

LEVELS={
 "nursery":"Bölcsőde / 0–3 év",
 "kindergarten":"Óvoda / 3–6 év",
 "primary":"Népiskola",
 "secondary":"Középiskola",
 "tertiary":"Felsőoktatás",
 "adult":"Felnőttoktatás"
}

def esc(v): return html.escape(str(v or ""),quote=True)

def normalized_url(value):
    if not value:return ""
    parts=urlsplit(str(value).strip())
    query=urlencode([(k,v) for k,v in parse_qsl(parts.query,keep_blank_values=True) if not k.lower().startswith("utm_")])
    path=parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(),parts.netloc.lower(),path,query,""))

def audit_text(h):
    if not h:return "A weboldal automatikus ellenőrzéséről még nincs adat."
    s=h.get("status")
    if s=="relevant-content-found":return "A legutóbbi webaudit releváns magyar vagy többnyelvű tartalmat talált a saját oldalon."
    if s=="reachable-no-relevant-keywords":return "A weboldal elérhető, de a legutóbbi audit nem talált rajta külön magyar tartalmat."
    if s=="no-website":return "Ehhez a helyszínhez jelenleg nincs külön, igazolt saját weboldalunk."
    if s=="error":return "A weboldalt az utolsó automatikus ellenőrzéskor technikai okból nem sikerült beolvasni."
    return "A weboldal ellenőrzése folyamatban van."

for x in ed.get("institutions",[]):
    h=health_by_id.get(x["id"])
    levels=", ".join(LEVELS.get(v,v) for v in x.get("level",[]))
    links=[]
    if x.get("website"):links.append(f'<a class="btn primary" href="{esc(x["website"])}" target="_blank" rel="noopener external">Intézmény oldala</a>')
    separate_source=x.get("sourceUrl") and normalized_url(x.get("sourceUrl"))!=normalized_url(x.get("website"))
    if separate_source:links.append(f'<a class="btn" href="{esc(x["sourceUrl"])}" target="_blank" rel="noopener external">Igazoló forrás</a>')
    matches=[]
    if h:
        for group,vals in (h.get("matches") or {}).items():
            matches.extend(vals)
    matches_html=", ".join(sorted(set(matches)))
    page_url=austria_canonical("education", x)
    entity_id=primary_entity_id(page_url, "#education")
    record_verified=str(x.get("verifiedAt") or x.get("profileVerifiedAt") or "")[:10]
    publisher={"@type":"Organization","@id":BASE_URL+"/#publisher","name":"Ausztriai Magyar Egyesületek és Szervezetek Központi Szövetsége","url":"https://www.kozpontiszovetseg.at/","identifier":{"@type":"PropertyValue","propertyID":"ZVR","value":"079797621"}}
    edu_schema={"@type":"EducationalOrganization","@id":entity_id,"name":x["name"],"description":x["summary"],
       "url":x.get("website") or page_url,
       **({"sameAs":[x.get("website")]} if x.get("website") else {}),
       "areaServed":{"@type":"City","name":x["city"]},
       "location":{"@type":"Place","address":{"@type":"PostalAddress","addressLocality":x["city"],"addressCountry":"AT"}},
       **({"dateModified":record_verified} if record_verified else {})}
    schema={"@context":"https://schema.org","@graph":[
      {"@type":"ProfilePage","@id":page_url+"#page","name":x["name"]+" | Magyar oktatás Ausztriában","url":page_url,"inLanguage":"hu-AT","mainEntity":{"@id":entity_id},"isPartOf":{"@id":BASE_URL+"/#website"},"publisher":{"@id":BASE_URL+"/#publisher"},**({"dateModified":record_verified} if record_verified else {})},
      edu_schema,publisher,
      {"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Magyar Programok Ausztriában","item":BASE_URL+"/"},
        {"@type":"ListItem","position":2,"name":"Magyar oktatás","item":BASE_URL+"/#oktatas"},
        {"@type":"ListItem","position":3,"name":x["name"],"item":page_url}
      ]}
    ]}
    schema=canonical_mirror_graph(ROOT, page_url, schema)
    body=f'''<!doctype html><html lang="hu-AT"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="icon" href="https://www.diaszporaterkep.hu/favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(x["name"])} | Magyar oktatás Ausztriában</title><meta name="description" content="{esc(x["summary"])}"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{esc(page_url)}"><meta property="og:type" content="website"><meta property="og:title" content="{esc(x["name"])}"><meta property="og:description" content="{esc(x["summary"])}"><meta property="og:url" content="{esc(page_url)}"><meta property="og:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:alt" content="DORAPP – Magyar diaszpóra-térkép"><meta name="twitter:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg"><meta name="twitter:card" content="summary_large_image"><link rel="stylesheet" href="../styles.css"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("</","<\\/")}</script></head><body><header class="topbar"><div class="wrap navrow"><a class="brand" href="../"><span class="mark">AT×HU</span><span>Magyar Programok Ausztriában</span></a><nav><a href="../#vilag">Térkép</a><a href="../#szervezetek">Közösségek</a><a href="../countries/at/#oktatas">Oktatás</a><a href="../#programnaptar">Programok</a></nav></div></header><main><section class="hero"><div class="wrap"><div class="eyebrow">{esc(states.get(x["state"],x["state"]))} · {esc(x["city"])} · {esc(x["type"])}</div><h1>{esc(x["name"])}</h1><p class="lead">{profile_emphasis(x["summary"], x)}</p><div class="hero-actions">{"".join(links)}</div></div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Oktatási adatok</h2></div><div><p><strong>Hely:</strong> {esc(x["city"])}, {esc(states.get(x["state"],x["state"]))}<br><strong>Szint:</strong> {esc(levels)}<br><strong>Típus:</strong> {esc(x["type"])}{f'<br><strong>Utoljára igazolt tanév:</strong> {esc(x.get("verifiedPeriod"))}' if x.get("verifiedPeriod") else ""}</p></div></div></section><section class="section"><div class="wrap trust-grid"><div><h2>Weboldal-ellenőrzés</h2></div><div><p>{esc(audit_text(h))}</p>{f'<p><strong>Ellenőrzött oldalak:</strong> {h.get("pagesChecked",0)}</p>' if h else ''}{f'<p><strong>Talált kifejezések:</strong> {esc(matches_html)}</p>' if matches_html else ''}</div></div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Forrás</h2></div><div><p>Az oktatási helyet csak ellenőrizhető intézményi vagy szerkesztőségi forrás alapján tartjuk nyilván.</p>{f'<p><a href="{esc(x.get("sourceUrl"))}" target="_blank" rel="noopener external">Forrás megnyitása</a></p>' if separate_source else ''}</div></div></section></main><footer><div class="wrap footer-grid"><div><b>Magyar Programok Ausztriában</b><p>Magyar oktatási lehetőségek, közösségek és programok egész Ausztriában.</p></div><div><a href="../countries/at/#oktatas">Vissza az oktatási keresőhöz</a></div><div><p>Ha egy intézmény kínálata megváltozik, mindig a legfrissebb hivatalos közlés az irányadó.</p><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a><br>A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:marketing@kozpontiszovetseg.at">marketing@kozpontiszovetseg.at</a></div></div></footer><script src="../ui.js?v={COUNTRY_MENU_VERSION}" defer></script></body></html>'''
    (OUT/f'{x["id"]}.html').write_text(body,encoding="utf-8")

print(f"education_profiles={len(ed.get('institutions',[]))}")

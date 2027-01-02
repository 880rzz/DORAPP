#!/usr/bin/env python3
import json, html
from pathlib import Path
from urllib.parse import quote
from event_time import archived
from update_events import apply_editorial_event_details
from event_aliases import write_event_alias_pages
from global_profile_schema import profile_title, profile_snippet, EVENT_STATUS_LABELS, PUBLISHER, PUBLISHER_ID, SOCIAL_IMAGE, SOCIAL_IMAGE_ALT, iso_date_or_datetime, public_http_url, verified_event_schema

from country_navigation import country_navigation, COUNTRY_MENU_VERSION
from profile_emphasis import profile_emphasis

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
BASE="https://www.diaszporaterkep.hu"

def read(p,d):
    try:return json.loads(p.read_text(encoding="utf-8"))
    except Exception:return d

def esc(v): return html.escape(str(v or ""),quote=True)

def main():
    # Generated event profiles are canonical build artifacts: remove stale pages first.
    for country_dir in (ROOT/"countries").glob("*") if (ROOT/"countries").exists() else []:
        event_dir=country_dir/"events"
        if event_dir.exists():
            for path in event_dir.glob("*.html"): path.unlink()
    registry=read(DATA/"global.json",{"countries":[]})
    generated=0
    for c in registry.get("countries",[]):
        iso=c.get("iso2")
        if not iso: continue
        country_name=c.get("name",{}).get("hu") or c.get("name",{}).get("en") or iso.upper()
        doc=read(DATA/"countries"/iso/"events.json",{"events":[]})
        ids=set()
        rows = [*doc.get("events",doc.get("items",[])), *doc.get("archive",[])]
        for e in apply_editorial_event_details(rows):
            eid=e.get("id")
            name=e.get("name") or e.get("title")
            if not eid or not name: continue
            out=ROOT/"countries"/iso/"events"
            out.mkdir(parents=True,exist_ok=True)
            # Keep canonical URLs byte-for-byte aligned with sitemap and search links.
            # The generated filesystem name remains unchanged, while non-ASCII IDs
            # are percent-encoded in all public URL-bearing fields.
            url=f"{BASE}/countries/{iso}/events/{quote(str(eid), safe='')}.html"
            start=iso_date_or_datetime(e.get("startDate") or e.get("date"))
            locality=e.get("city") or country_name
            title=profile_title(name, locality, start)
            desc=e.get("description") or f"{name} – magyar diaszpóra-program. Ország: {country_name}."
            source=e.get("sourceUrl")
            source_link=(f'<a class="btn primary" href="{esc(source)}" target="_blank" rel="noopener external">Eredeti forrás</a>' if public_http_url(source) else "")
            verified=e.get("verifiedAt") if iso_date_or_datetime(e.get("verifiedAt")) and public_http_url(source) else None
            event=verified_event_schema(e,url,name,country_name)
            bread_id=url+"#breadcrumb"
            page={"@type":"WebPage","@id":url+"#page","url":url,"name":title,"description":desc,"inLanguage":"hu","isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":PUBLISHER_ID},"breadcrumb":{"@id":bread_id}}
            if event: page["mainEntity"]={"@id":event["@id"]}
            schema={"@context":"https://schema.org","@graph":[
                page, *([event] if event else []), PUBLISHER,
                {"@type":"BreadcrumbList","@id":bread_id,"itemListElement":[
                    {"@type":"ListItem","position":1,"name":"DORAPP","item":BASE+"/"},
                    {"@type":"ListItem","position":2,"name":country_name,"item":f"{BASE}/countries/{iso}/"},
                    {"@type":"ListItem","position":3,"name":name,"item":url}
                ]}
            ]}
            detail_rows=[]
            if archived(start, e.get("endDate")):
                detail_rows.append('<strong>Archív program:</strong> ez az esemény már elmúlt.')
            if e.get("editorialSourceUrl") != source and public_http_url(e.get("editorialSourceUrl")):
                detail_rows.append(f'<a href="{esc(e["editorialSourceUrl"])}" target="_blank" rel="noopener external">Kiegészítő eseményforrás</a>')
            location=event["location"] if event else {}
            if location.get("@type")=="VirtualLocation":
                detail_rows.append(f'<strong>Helyszín:</strong> <a href="{esc(location["url"])}" target="_blank" rel="noopener external">Online esemény</a>')
            else:
                if e.get("city"): detail_rows.append(f'<strong>Város:</strong> {esc(e["city"])}')
                if e.get("venue") and not public_http_url(e["venue"]): detail_rows.append(f'<strong>Helyszín:</strong> {esc(e["venue"])}')
                if e.get("address"): detail_rows.append(f'<strong>Cím:</strong> {esc(e["address"])}')
            if event and event.get("endDate"): detail_rows.append(f'<strong>Befejezés:</strong> <time datetime="{esc(event["endDate"])}">{esc(event["endDate"])}</time>')
            if event and event.get("eventStatus"): detail_rows.append(f'<strong>Programállapot:</strong> {esc(EVENT_STATUS_LABELS[event["eventStatus"]])}')
            if e.get("organizer"): detail_rows.append(f'<strong>Szervező:</strong> {esc(e["organizer"])}')
            if verified: detail_rows.append(f'<strong>Forrás ellenőrizve:</strong> <time datetime="{esc(verified)}">{esc(verified[:10])}</time>')
            details="<br>".join(detail_rows) or "Nincs külön nyilvános programadat megadva."
            jsonld=json.dumps(schema,ensure_ascii=False).replace("</","<\\/")
            snippet=profile_snippet(name, desc, locality, start or '')
            body=f'''<!doctype html><html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><meta name="description" content="{esc(snippet)}"><meta name="author" content="DÖR szerkesztősége · UKKV Wien"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{url}"><link rel="alternate" type="text/plain" href="../../../llms.txt" title="LLM információ"><meta property="og:type" content="website"><meta property="og:site_name" content="DÖR – Diaszpóra Térkép"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(snippet)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SOCIAL_IMAGE}"><meta property="og:image:alt" content="{SOCIAL_IMAGE_ALT}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SOCIAL_IMAGE}"><meta name="twitter:image:alt" content="{SOCIAL_IMAGE_ALT}"><link rel="stylesheet" href="../../../styles.css"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script type="application/ld+json">{jsonld}</script></head><body><a class="skip" href="#content">Ugrás a tartalomhoz</a><header class="topbar"><div class="wrap navrow"><a class="brand" href="../"><span class="mark">HU</span><span>DORAPP</span></a>{country_navigation(country_name, country_url="../", world_url="../../../#vilag")}</div></header><main id="content"><section class="hero"><div class="wrap"><div class="eyebrow">{esc(country_name)} · {esc(start or "Időpont ellenőrzés alatt")}</div><h1>{esc(name)}</h1><p class="lead">{profile_emphasis(desc, e)}</p><div class="hero-actions">{source_link}</div></div></section><section class="section"><div class="wrap trust-grid"><div><h2>Programadatok</h2></div><div><p>{details}</p></div></div></section></main><footer><div class="wrap footer-grid"><div><b>DORAPP</b><p>Forrásalapú magyar diaszpóra-címtár és programnaptár.</p></div><div><a href="../../../forrasok.html">Források és módszertan</a><br><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div><div class="site-credit">A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:dor@ukkv.at">dor@ukkv.at</a></div></div></footer><script src="../../../ui.js?v={COUNTRY_MENU_VERSION}-ukkv-contact" defer></script></body></html>'''
            (out/f"{eid}.html").write_text(body,encoding="utf-8")
            generated+=1
            ids.add(eid)
        write_event_alias_pages(ROOT/"countries"/iso/"events",iso,ids)
    print(f"Generated worldwide event profiles={generated}")

if __name__=="__main__":
    main()

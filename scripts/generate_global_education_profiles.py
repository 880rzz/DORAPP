#!/usr/bin/env python3
import html
import json
from pathlib import Path
from encyclopedia import encyclopedia_badge, load_registry, lookup_organization
from global_profile_schema import profile_title, profile_snippet, PUBLISHER, PUBLISHER_ID, SOCIAL_IMAGE, SOCIAL_IMAGE_ALT, profile_geo, public_http_url

from country_navigation import country_navigation, COUNTRY_MENU_VERSION
from profile_emphasis import profile_emphasis

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
BASE="https://www.diaszporaterkep.hu"

def read(path,default):
    try:return json.loads(path.read_text(encoding="utf-8"))
    except Exception:return default

def esc(value):
    return html.escape(str(value or ""),quote=True)

def evidence_rows(items):
    rows=[]
    for item in items or []:
        if not isinstance(item,dict) or not item.get("url"): continue
        rows.append(f'<li><a href="{esc(item["url"])}" target="_blank" rel="noopener external">{esc(item.get("label") or "Ellenőrző forrás")}</a></li>')
    return "".join(rows)

EDUCATION_TYPE_LABELS = {
    "weekend/community hungarian school": "hétvégi magyar közösségi iskola",
    "weekend/community school": "hétvégi közösségi iskola",
    "community hungarian school": "magyar közösségi iskola",
    "hungarian heritage/community school": "magyar örökségnyelvi közösségi iskola",
    "weekend/community school and kindergarten": "hétvégi közösségi iskola és óvoda",
    "hungarian education and development centre": "magyar oktatási és fejlesztő központ",
    "hungarian history education": "magyar történelmi oktatás",
    "arts and hungarian cultural education": "művészeti és magyar kulturális oktatás",
    "hungarian heritage school programs": "magyar örökségnyelvi iskolai programok",
    "hungarian heritage language school": "magyar örökségnyelvi iskola",
    "hungarian language and heritage school": "magyar nyelvi és örökségőrző iskola",
    "weekend school": "hétvégi iskola",
    "host-institution hungarian mother-tongue program": "magyar anyanyelvi program fogadóintézményben",
    "hungarian kindergarten and weekend school": "magyar óvoda és hétvégi iskola",
    "online hungarian school": "online magyar iskola",
    "hungarian community school": "magyar közösségi iskola",
    "hungarian community language school": "magyar közösségi nyelviskola",
    "hungarian kindergarten and community school": "magyar óvoda és közösségi iskola",
}


def education_type_label(value):
    label = str(value or "").strip()
    return EDUCATION_TYPE_LABELS.get(label.casefold(), label or "Oktatás")


def main():
    encyclopedia = load_registry()
    registry=read(DATA/"global.json",{"countries":[]})
    generated=0
    for country in registry.get("countries",[]):
        iso=country["iso2"]
        source=DATA/"countries"/iso/"education.json"
        if not source.exists(): continue
        doc=read(source,{"institutions":[]})
        org_doc=read(DATA/"countries"/iso/"organizations.json",{"states":[]})
        org_by_id={o["id"]:o for o in org_doc.get("organizations",org_doc.get("items",[])) if o.get("id")}
        org_names={o.get("name") for o in org_by_id.values()}
        region_labels={str(x.get("id")):str(x.get("name") or x.get("id")) for x in (org_doc.get("states") or org_doc.get("regions") or []) if x.get("id")}
        country_name=country.get("name",{}).get("hu") or country.get("name",{}).get("en") or iso.upper()
        for item in doc.get("institutions",doc.get("education",doc.get("items",[]))):
            entity_id=item.get("id")
            if not entity_id or not item.get("name"): continue
            output=ROOT/"countries"/iso/"education"
            output.mkdir(parents=True,exist_ok=True)
            url=f"{BASE}/countries/{iso}/education/{entity_id}.html"
            country_url=f"{BASE}/countries/{iso}/"
            raw_region=item.get("region") or item.get("state")
            region=region_labels.get(str(raw_region),raw_region)
            geo=profile_geo(item, country_name, region)
            locality=geo.get("location")
            title_place=locality["name"] if locality else region or country_name
            title=profile_title(item['name'], title_place, education=True)
            if item["name"] in org_names:
                title=title.removesuffix(" | DÖR") + " | Oktatás"
            description=item.get("summary") or item.get("intro") or f"{item['name']} magyar oktatási adatlapja. Ország: {country_name}."
            verified=item.get("verifiedAt")
            record_class=item.get("recordClass")
            entity_type={"course":"Course","location":"Place","education-unit":"Thing"}.get(record_class,"EducationalOrganization")
            if record_class=="education-unit" and "helyszín" in str(item.get("type") or ""):
                entity_type="Place"
            page_type="ProfilePage" if entity_type=="EducationalOrganization" else "WebPage"
            entity={"@type":entity_type,"@id":url+"#entity","name":item["name"],"description":description,"mainEntityOfPage":{"@id":url+"#page"}}
            if entity_type=="EducationalOrganization":
                entity.update(geo)
            elif entity_type=="Place" and locality:
                entity["containedInPlace"]=locality
            if public_http_url(item.get("website")): entity["url"]=item["website"]
            wiki_row = lookup_organization(encyclopedia, iso, entity_id)
            wiki = wiki_row.get("wikipedia", []) if wiki_row.get("profileKind") == "education" else []
            if wiki: entity["sameAs"] = wiki
            operator_id=item.get("operatorId") or item.get("parentOrganizationId")
            operator_row=org_by_id.get(operator_id) or {}
            operator_url=f"{BASE}/countries/{iso}/organizations/{operator_id}.html" if operator_id and operator_row.get("name") and (ROOT/"countries"/iso/"organizations"/f"{operator_id}.html").exists() else ""
            if entity_type=="Course" and operator_url:
                entity["provider"]={"@id":operator_url+"#entity","@type":"Organization","name":operator_row["name"]}
            schema={"@context":"https://schema.org","@graph":[
                {"@type":page_type,"@id":url+"#page","url":url,"name":title,"description":description,"inLanguage":"hu","mainEntity":{"@id":url+"#entity"},"isPartOf":{"@id":BASE+"/#website"},"publisher":{"@id":PUBLISHER_ID},"breadcrumb":{"@id":url+"#breadcrumb"},**({"spatialCoverage":locality} if locality and entity_type in {"Course","Thing"} else {})},
                entity,
                PUBLISHER,
                {"@type":"BreadcrumbList","@id":url+"#breadcrumb","itemListElement":[
                    {"@type":"ListItem","position":1,"name":"DORAPP","item":BASE+"/"},
                    {"@type":"ListItem","position":2,"name":country_name,"item":country_url},
                    {"@type":"ListItem","position":3,"name":item["name"],"item":url},
                ]},
            ]}
            evidence=[entry for entry in item.get("evidenceSources",[]) if isinstance(entry,dict) and public_http_url(entry.get("url"))]
            source=item.get("sourceUrl")
            if public_http_url(source) and not any(entry["url"]==source for entry in evidence):
                evidence.insert(0, {"url":source,"label":"A rekord forrásoldala"})
            actions=[]
            if item.get("website"):
                actions.append(f'<a class="btn primary" href="{esc(item["website"])}" target="_blank" rel="noopener external">Hivatalos oldal</a>')
            elif evidence:
                actions.append(f'<a class="btn primary" href="{esc(evidence[0]["url"])}" target="_blank" rel="noopener external">Forrásoldal</a>')
            operator=""
            if operator_row.get("name"):
                operator_name=esc(operator_row["name"])
                value=f'<a href="../organizations/{esc(operator_id)}.html">{operator_name}</a>' if operator_url else operator_name
                operator=f'<p><strong>Kapcsolódó szervezet:</strong> {value}</p>'
            source_list=evidence_rows(evidence) or "<li>Nincs külön nyilvános forrás megadva.</li>"
            venue=item.get("venue")
            venue_evidence=(item.get("fieldEvidence") or {}).get("venue")
            venue_evidence=venue_evidence if isinstance(venue_evidence,list) else [venue_evidence]
            has_venue_evidence=any(isinstance(entry,dict) and public_http_url(entry.get("url")) and entry.get("checkedAt") for entry in venue_evidence)
            venue_line=f'<br><strong>Foglalkozások helyszíne:</strong> {esc(venue)}' if isinstance(venue,str) and venue.strip() and has_venue_evidence else ""

            place=" · ".join(str(value) for value in [region,item.get("city"),"Oktatás"] if value)
            scope=f'<br><strong>Működési terület:</strong> {esc(geo["areaServed"]["name"])}' if entity_type=="EducationalOrganization" and geo.get("areaServed") else ""
            snippet=profile_snippet(item['name'], description, title_place)
            body=f'''<!doctype html><html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="icon" href="../../../favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(title)}</title><meta name="description" content="{esc(snippet)}"><meta name="author" content="DÖR szerkesztősége · UKKV Wien"><meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large"><link rel="canonical" href="{url}"><link rel="alternate" type="text/plain" href="../../../llms.txt" title="LLM információ"><meta property="og:type" content="profile"><meta property="og:site_name" content="DÖR – Diaszpóra Térkép"><meta property="og:title" content="{esc(item['name'])}"><meta property="og:description" content="{esc(snippet)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SOCIAL_IMAGE}"><meta property="og:image:alt" content="{SOCIAL_IMAGE_ALT}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SOCIAL_IMAGE}"><meta name="twitter:image:alt" content="{SOCIAL_IMAGE_ALT}"><meta name="twitter:title" content="{esc(item['name'])}"><meta name="twitter:description" content="{esc(snippet)}"><link rel="stylesheet" href="../../../styles.css?v=20261015-quality-1"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False).replace("</","<\\/")}</script></head><body><a class="skip" href="#content">Ugrás a tartalomhoz</a><header class="topbar"><div class="wrap navrow"><a class="brand" href="../"><span class="mark">HU</span><span>DORAPP · {esc(country_name)}</span></a>{country_navigation(country_name, country_url="../", world_url="../../../#vilag")}</div></header><main id="content"><section class="hero"><div class="wrap"><div class="eyebrow">{esc(place)}</div><h1>{esc(item['name'])}</h1><p class="lead">{profile_emphasis(description, item)}</p><div class="hero-actions">{"".join(actions)}{encyclopedia_badge(wiki)}</div></div></section><section class="section"><div class="wrap trust-grid"><div><h2>Oktatási adatok</h2></div><div><p><strong>Város:</strong> {esc(item.get("city") or "Nincs megadva")}<br><strong>Régió:</strong> {esc(region or "Nincs megadva")}<br><strong>Típus:</strong> {esc(education_type_label(item.get("type")))}{scope}{venue_line}</p>{operator}</div></div></section><section class="section muted"><div class="wrap trust-grid"><div><h2>Források és ellenőrzés</h2></div><div><p>A profilt a DORAPP nyilvános források alapján tartja karban.{(' Utolsó adatellenőrzés: <time datetime="'+esc(verified)+'">'+esc(verified)+'</time>.' if verified else '')}</p><ul class="source-list">{source_list}</ul><p><a href="{url}">Állandó DORAPP-adatlap</a> · <a href="../../../forrasok.html">Forráskezelés és módszertan</a></p></div></div></section></main><footer><div class="wrap footer-grid"><div><b>DORAPP</b><p>Forrásalapú magyar diaszpóra-címtár és programnaptár.</p></div><div><a href="../">Vissza {esc(country_name)} országoldalára</a></div><div><a href="../../../adatminoseg.html">Adatminőség</a><br><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div><div class="site-credit">A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:dor@ukkv.at">dor@ukkv.at</a></div></div></footer><script src="../../../ui.js?v={COUNTRY_MENU_VERSION}-ukkv-contact" defer></script></body></html>'''
            (output/f"{entity_id}.html").write_text(body,encoding="utf-8")
            generated+=1
    print(f"Generated worldwide education profiles={generated}")

if __name__=="__main__":
    main()

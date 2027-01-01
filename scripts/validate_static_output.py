#!/usr/bin/env python3
from public_education import public_education
import json,re,sys
from urllib.parse import quote
from pathlib import Path
from profile_evidence import austria_canonical, primary_entity_id, verified_public_roles
from audit_profile_surfaces import audit as audit_profile_surfaces
from event_aliases import event_alias_records
ROOT=Path(__file__).resolve().parents[1]
BASE="https://www.diaszporaterkep.hu"
org=json.loads((ROOT/"data/organizations.json").read_text(encoding="utf-8"))
edu=json.loads((ROOT/"data/education.json").read_text(encoding="utf-8"))
ev=json.loads((ROOT/"data/events.json").read_text(encoding="utf-8"))
globaldb=json.loads((ROOT/"data/global.json").read_text(encoding="utf-8"))
global_search=json.loads((ROOT/"data/global-search-index.json").read_text(encoding="utf-8"))
sitemap=(ROOT/"sitemap.xml").read_text(encoding="utf-8")
errors=[]
machine=json.loads((ROOT/"ai-entry.json").read_text(encoding="utf-8"))
calendar=json.loads((ROOT/"data/global-events.json").read_text(encoding="utf-8"))
coverage=machine.get("globalCoverage",{})
registry_rows=globaldb.get("countries",[])
counts={key:sum(c["researchStatus"]==key for c in registry_rows) for key in ("reviewed","partial","researching","unresearched","verified-zero")}
if (coverage.get("territories")!=len(registry_rows) or coverage.get("researchStatus")!=counts
        or coverage.get("organizationRecords")!=sum(c["counts"]["organizations"] for c in registry_rows)
        or coverage.get("calendarRecords")!=len(calendar["events"])
        or coverage.get("calendarGeneratedAt")!=calendar["generatedAt"]):
    errors.append("global trust data does not match the canonical country and calendar feeds")
quality=(ROOT/"adatminoseg.html").read_text(encoding="utf-8")
if "Globális lefedettség" not in quality or "Ausztria részletesen" not in quality:
    errors.append("data quality page mixes worldwide and Austrian coverage")
OLD_BASE="https://diaszpora.kozpontiszovetseg.at"
UI=(ROOT/"ui.js").read_text(encoding="utf-8")
if 'const GA_ID="G-1FC22JEX2F"' not in UI: errors.append("canonical consent-first GA ID missing from ui.js")
if "G-MR6ZXXL5JQ" in UI: errors.append("retired GA ID remains in ui.js")
if "https://wa.me/4367761655592" not in UI or 'aria-label","Írj nekünk WhatsAppon"' not in UI: errors.append("shared WhatsApp contact control missing or inaccessible")
DESIGN=(ROOT/"design-editorial.css").read_text(encoding="utf-8")
for token in ("--text:#26352D", "--muted:#5C655C", "--accent:#183F35", "--max:1280px", "letter-spacing:0"):
    if token not in DESIGN: errors.append(f"editorial design token missing: {token}")
STYLES=(ROOT/"styles.css").read_text(encoding="utf-8")
if "whatsapp-fab" not in STYLES: errors.append("WhatsApp control styling missing")
for token in ("width:44px;height:44px", "background:#5f6368", ".whatsapp-fab svg{width:22px;height:22px"):
    if token not in STYLES: errors.append(f"compact gray WhatsApp control regression: missing {token}")
BMI=next((x for x in org.get("organizations",[]) if x.get("id")=="becsi-magyar-iskola"),None)
if not BMI: errors.append("Bécsi Magyar Iskola canonical record missing")
else:
    if BMI.get("parentOrganizationId")!="kozponti-szovetseg": errors.append("Bécsi Magyar Iskola parent relationship missing")
    if BMI.get("email")!="marketing@kozpontiszovetseg.at": errors.append("Bécsi Magyar Iskola public contact email mismatch")
    if BMI.get("phone")!="+43 677 616 555 92": errors.append("Bécsi Magyar Iskola WhatsApp contact mismatch")

public_files=[
    ROOT/"index.html", ROOT/"forrasok.html", ROOT/"szervezet.html",
    ROOT/"ai.txt", ROOT/"llms.txt", ROOT/"robots.txt", ROOT/"sitemap.xml",
    ROOT/"entity.jsonld", ROOT/"ai-entry.json",
]
public_files.extend(ROOT.rglob("*.html"))
for path in dict.fromkeys(public_files):
    if path.exists() and path.suffix==".html" and not path.name.startswith("google") and "design-editorial.css?v=atlas-20261205-1" not in path.read_text(encoding="utf-8"):
        errors.append(f"editorial design layer missing: {path.relative_to(ROOT)}")
    if path.exists() and OLD_BASE in path.read_text(encoding="utf-8"):
        errors.append(f"retired production domain remains in public output: {path.relative_to(ROOT)}")

def check_page(path,canonical,entity_id=None):
    p=ROOT/path
    if not p.exists():
        errors.append(f"missing generated page: {path}")
        return
    text=p.read_text(encoding="utf-8")
    if f'<link rel="canonical" href="{canonical}">' not in text:
        errors.append(f"canonical mismatch: {path}")
    if f'<meta name="robots" content="index,follow' not in text:
        errors.append(f"robots meta missing: {path}")
    if "googletagmanager.com/gtag/js" in text or "gtag('config','G-MR6ZXXL5JQ')" in text:
        errors.append(f"non-consent analytics bootstrap present: {path}")
    if "ui.js" not in text:
        errors.append(f"shared consent/navigation controller missing: {path}")
    if "Bécsi Magyar Iskola" not in text or "Be Smart Kids Club" not in text:
        errors.append(f"creator attribution missing: {path}")
    if canonical not in sitemap:
        errors.append(f"sitemap missing: {canonical}")
    blocks=re.findall(r'<script type="application/ld\+json">(.*?)</script>',text,re.S)
    if not blocks:
        errors.append(f"json-ld missing: {path}")
        return
    try:
        payload=json.loads(blocks[0].replace("<\\/","</"))
    except Exception as ex:
        errors.append(f"invalid json-ld: {path} -> {ex}")
        return
    graph=payload.get("@graph",[]) if isinstance(payload,dict) else []
    ids={x.get("@id") for x in graph if isinstance(x,dict)}
    if canonical+"#page" not in ids:
        errors.append(f"page schema id mismatch: {path}")
    if entity_id and entity_id not in ids:
        errors.append(f"entity schema id mismatch: {path}")

for x in org.get("organizations",[]):
    url=austria_canonical("organizations", x)
    check_page(f'szervezetek/{x["id"]}.html',url,primary_entity_id(url, "#organization"))
    if verified_public_roles(x.get("people")) != (x.get("people") or []):
        errors.append(f"public people lack substantiated role and source: {x['id']}")
for x in edu.get("institutions",[]):
    url=austria_canonical("education", x)
    check_page(f'oktatas/{x["id"]}.html',url,primary_entity_id(url, "#education"))
for x in [*ev.get("events",[]),*ev.get("archive",[])]:
    url=austria_canonical("events", x)
    check_page(f'esemenyek/{x["id"]}.html',url)

active_event_ids={x["id"] for x in [*ev.get("events",[]),*ev.get("archive",[])]}
event_aliases=event_alias_records("at",active_event_ids)
expected_event_pages={f"{eid}.html" for eid in active_event_ids | set(event_aliases)}
for old,new in event_aliases.items():
    expected_target=f"{BASE}/countries/at/events/{quote(new)}.html"
    for folder in ("esemenyek","countries/at/events"):
        page=ROOT/folder/f"{old}.html"
        if not page.exists():
            errors.append(f"missing reviewed event alias: {folder}/{old}")
            continue
        copy=page.read_text(encoding="utf-8")
        if f'<meta http-equiv="refresh" content="0;url={expected_target}">' not in copy or '<meta name="robots" content="noindex,follow">' not in copy:
            errors.append(f"invalid reviewed event alias: {folder}/{old}")
manifest=json.loads((ROOT/"data/countries/datasets.json").read_text(encoding="utf-8"))
for c in globaldb["countries"]:
    iso=c["iso2"]
    expected={f for f,k in (("organizations.json","entities"),("education.json","education"),("events.json","events"))
              if c["counts"].get(k,0) or (ROOT/"data/countries"/iso/f).is_file()}
    if set(manifest.get(iso,[]))!=expected or iso not in manifest:
        errors.append(f"incorrect country dataset manifest: {iso}")
for path in (ROOT/"esemenyek").glob("*.html"):
    if path.name not in expected_event_pages:
        errors.append(f"stale generated event page: esemenyek/{path.name}")

for country in globaldb.get("countries",[]):
    iso=country["iso2"]
    path=ROOT/"countries"/iso/"index.html"
    canonical=f"{BASE}/countries/{iso}/"
    if not path.exists():
        errors.append(f"missing generated country page: countries/{iso}/index.html")
        continue
    text=path.read_text(encoding="utf-8")
    if f'<link rel="canonical" href="{canonical}">' not in text: errors.append(f"canonical mismatch: countries/{iso}/index.html")
    ready=country.get("researchStatus") in {"reviewed","verified-zero"}
    expected_robots='index,follow' if ready else 'noindex,follow'
    if f'<meta name="robots" content="{expected_robots}"' not in text: errors.append(f"robots meta mismatch: countries/{iso}/index.html")
    if "googletagmanager.com/gtag/js" in text: errors.append(f"non-consent analytics bootstrap present: countries/{iso}/index.html")
    if "ui.js" not in text: errors.append(f"shared consent/navigation controller missing: countries/{iso}/index.html")
    if 'id="terkep"' not in text or "country-map-board" not in text:
        errors.append(f"country territorial map missing: countries/{iso}/index.html")
    data_dir=ROOT/"data"/"countries"/iso
    has_country_data=False
    for data_name, keys in (("organizations.json",("organizations","items")),("education.json",("institutions","education","items")),("events.json",("events","items"))):
        dp=data_dir/data_name
        if not dp.exists(): continue
        doc=json.loads(dp.read_text(encoding="utf-8"))
        if any(isinstance(doc.get(k),list) and doc.get(k) for k in keys):
            has_country_data=True
    if has_country_data:
        for token in ('id="kereso"','id="countryOrgGrid"','id="countryEducationGrid"','id="countryEventGrid"',"country.js"):
            if token not in text: errors.append(f"Austria-parity country component missing ({token}): countries/{iso}/index.html")
    if ready and canonical not in sitemap: errors.append(f"sitemap missing: {canonical}")
    if not ready and f"<loc>{canonical}</loc>" in sitemap: errors.append(f"unfinished country leaked into sitemap: {canonical}")
    blocks=re.findall(r'<script type="application/ld\+json">(.*?)</script>',text,re.S)
    try:
        payload=json.loads(blocks[0])
        if payload.get("@type")!="CollectionPage" or payload.get("url")!=canonical:
            errors.append(f"country schema mismatch: countries/{iso}/index.html")
    except Exception as ex:
        errors.append(f"invalid country json-ld: countries/{iso}/index.html -> {ex}")

for country in globaldb.get("countries",[]):
    iso=country["iso2"]
    org_path=ROOT/"data"/"countries"/iso/"organizations.json"
    if not org_path.exists(): continue
    odoc=json.loads(org_path.read_text(encoding="utf-8"))
    for item in odoc.get("organizations",odoc.get("items",[])):
        if item.get("entityClass")=="activity" or not item.get("id"): continue
        profile=ROOT/"countries"/iso/"organizations"/f"{item['id']}.html"
        if not profile.exists():
            errors.append(f"missing global organization profile: {iso}/{item['id']}")
            continue
        profile_text=profile.read_text(encoding="utf-8")
        tokens=("Adatgazda és ellenőrzés",'name="author"','rel="alternate"')
        for label, field in (("Programforrások", "calendarSources"), ("További programforrások", "eventSources"), ("Közösségi oldalak és nyilvános csatornák", "publicChannels")):
            if (f"<h2>{label}</h2>" in profile_text) != bool(item.get(field)):
                errors.append(f"organization source section does not match data ({label}): {iso}/{item['id']}")
        if iso != "at" or bool(item.get("parentOrganizationId") or item.get("regionalNetworks") or any(a.get("organization") or a.get("organizationId") for a in (item.get("affiliations") or []))):
            tokens+=("Kapcsolati háló",)
        if iso == "at":
            has_civil = any(m.get("kind") != "jurisdiction" for m in (item.get("memberships") or []))
            has_church = any(m.get("kind") == "jurisdiction" for m in (item.get("memberships") or []))
            legacy=ROOT/"szervezetek"/f"{item['id']}.html"
            for output, body in ((str(profile), profile_text), (str(legacy), legacy.read_text(encoding="utf-8") if legacy.exists() else "")):
                if ('id="ernyoszervezet"' in body) != has_civil or ('id="egyhazi-kapcsolat"' in body) != has_church:
                    errors.append(f"incorrect displayed umbrella or church relationships: {output}")
                if 'Jelenleg nincs igazolt ernyőszervezeti tagság' in body:
                    errors.append(f"umbrella placeholder shown: {output}")
        for token in tokens:
            if token not in profile_text:
                errors.append(f"rich organization profile layer missing ({token}): {iso}/{item['id']}")
        blocks=re.findall(r'<script type="application/ld\+json">(.*?)</script>',profile_text,re.S)
        try:
            payload=json.loads(blocks[0].replace("<\\/","</"))
            graph=payload.get("@graph",[])
            page=next(x for x in graph if x.get("@type")=="ProfilePage")
            entity=next(x for x in graph if x.get("@type")=="Organization" and x.get("@id")==f"{BASE}/countries/{iso}/organizations/{item['id']}.html#entity")
            if page.get("publisher",{}).get("@id")!=BASE+"/#publisher" or page.get("inLanguage")!="hu":
                errors.append(f"profile E-E-A-T schema incomplete: {iso}/{item['id']}")
            if not entity.get("mainEntityOfPage"):
                errors.append(f"organization entity schema incomplete: {iso}/{item['id']}")
        except Exception as ex:
            errors.append(f"invalid global organization profile schema: {iso}/{item['id']} -> {ex}")

for country in globaldb.get("countries",[]):
    iso=country["iso2"]
    edu_path=ROOT/"data"/"countries"/iso/"education.json"
    if not edu_path.exists(): continue
    edoc=json.loads(edu_path.read_text(encoding="utf-8"))
    for item in edoc.get("institutions",edoc.get("education",edoc.get("items",[]))):
        if not item.get("id"): continue
        profile=ROOT/"countries"/iso/"education"/f"{item['id']}.html"
        if not profile.exists():
            errors.append(f"missing global education profile: {iso}/{item['id']}")
            continue
        profile_text=profile.read_text(encoding="utf-8")
        for token in ("Források és ellenőrzés",'name="author"','rel="alternate"',"ui.js"):
            if token not in profile_text:
                errors.append(f"rich education profile layer missing ({token}): {iso}/{item['id']}")
        blocks=re.findall(r'<script type="application/ld\+json">(.*?)</script>',profile_text,re.S)
        try:
            payload=json.loads(blocks[0].replace("<\\/","</"))
            graph=payload.get("@graph",[])
            page=next(x for x in graph if x.get("@type") in {"ProfilePage","WebPage"} and x.get("@id","").endswith("#page"))
            entity=next(x for x in graph if x.get("@type") in {"EducationalOrganization","Course","Place","Thing"} and x.get("@id","").endswith("#entity"))
            if page.get("publisher",{}).get("@id")!=BASE+"/#publisher" or page.get("inLanguage")!="hu":
                errors.append(f"education profile E-E-A-T schema incomplete: {iso}/{item['id']}")
            if not entity.get("mainEntityOfPage"):
                errors.append(f"education entity schema incomplete: {iso}/{item['id']}")
        except Exception as ex:
            errors.append(f"invalid global education profile schema: {iso}/{item['id']} -> {ex}")

for p in ("llms.txt","ai.txt","ai-entry.json","entity.jsonld","robots.txt","sitemap.xml","forrasok.html","adatminoseg.html","ui.js","world.js","country.js","data/global-search-index.json","data/global-events.json","data/human-language-audit.json","data/ecosystem-quality-audit.json","docs/content-ui-policy.md"):
    if not (ROOT/p).exists(): errors.append(f"missing trust/search artifact: {p}")

registry_country_ids={c.get("iso2") for c in globaldb.get("countries",[]) if c.get("iso2")}
search_country_ids={x.get("country") for x in global_search.get("items",[]) if x.get("type")=="country"}
if search_country_ids != registry_country_ids:
    errors.append(f"global search country coverage mismatch: {len(search_country_ids)} != {len(registry_country_ids)}")

expected_directory=[]
for country in globaldb.get("countries",[]):
    reviewed=country.get("researchStatus") in {"reviewed","verified-zero"}
    iso=country.get("iso2")
    base=ROOT/"data"/"countries"/iso
    odoc=json.loads((base/"organizations.json").read_text(encoding="utf-8")) if (base/"organizations.json").exists() else {}
    edoc=json.loads((base/"education.json").read_text(encoding="utf-8")) if (base/"education.json").exists() else {}
    for org_item in odoc.get("organizations",odoc.get("items",[])):
        if not org_item.get("id") or org_item.get("entityClass")=="activity" or org_item.get("status") in {"candidate","unverified","needs-review","needs_review"}:
            continue
        verified=bool(org_item.get("profileVerifiedAt") and any(
            isinstance(e,dict) and e.get("url") and e.get("type") in {"official","government","institutional","registry"}
            for e in (org_item.get("evidenceSources") or [])
        ))
        if reviewed or verified:
            expected_directory.append((iso,org_item.get("id")))
    for school in edoc.get("institutions",edoc.get("education",edoc.get("items",[]))):
        if public_education(school, reviewed):
            expected_directory.append((iso, school["id"]))
            target = f"countries/{iso}/education/{school['id']}.html"
            if f"/{target}</loc>" not in sitemap:
                errors.append(f"missing published education sitemap URL: {target}")
directory_items=[x for x in global_search.get("items",[]) if x.get("type")=="organization"]
actual_directory={(x.get("country"),x.get("id")) for x in directory_items}
if actual_directory != set(expected_directory):
    errors.append(f"homepage organization directory coverage mismatch: {len(actual_directory)} != {len(expected_directory)}")
for item in directory_items:
    if not item.get("entityType") or not item.get("category") or not item.get("href") or "summary" not in item:
        errors.append(f"homepage organization search item incomplete: {item.get('country')}/{item.get('id')}")

quality_text=(ROOT/"adatminoseg.html").read_text(encoding="utf-8")
for token in ('href="./#vilag"','href="./#szervezetek"','href="./countries/at/#oktatas"','href="./#programnaptar"'):
    if token not in quality_text:
        errors.append(f"data-quality navigation target missing: {token}")
quality_expectations=(
    (f'<strong>{len(org.get("organizations",[]))}</strong> nyilvántartott közösség és intézmény', "organization count"),
    (f'<strong>{len(edu.get("institutions",[]))}</strong> oktatási lehetőség', "education count"),
    (f'<strong>{len(ev.get("events",[]))}</strong> forrással rendelkező program', "event count"),
    (f'Szervezeti adat frissítve: {org.get("updated")}', "organization timestamp"),
    (f'Oktatási adat frissítve: {edu.get("updated")}', "education timestamp"),
    (f'Eseményadat frissítve: {ev.get("updated")}', "event timestamp"),
)
for token,label in quality_expectations:
    if token not in quality_text:
        errors.append(f"stale data-quality page: {label} does not match canonical data")

ai_entry=json.loads((ROOT/"ai-entry.json").read_text(encoding="utf-8"))
for key,expected in (
    ("organizations",len(org.get("organizations",[]))),
    ("education",len(edu.get("institutions",[]))),
    ("events",len(ev.get("events",[]))),
):
    if ai_entry.get("counts",{}).get(key)!=expected:
        errors.append(f"stale ai-entry count: {key}")

taxonomy_audit=json.loads((ROOT/"data/taxonomy-audit.json").read_text(encoding="utf-8"))
for key,expected in (
    ("organizations",len(org.get("organizations",[]))),
    ("education",len(edu.get("institutions",[]))),
    ("events",len(ev.get("events",[]))+len(ev.get("archive",[]))),
):
    if taxonomy_audit.get("summary",{}).get(key)!=expected:
        errors.append(f"stale taxonomy-audit count: {key}")

roadmap_path="fejlesztesi-terv.html"
roadmap_url=BASE+"/"+roadmap_path
roadmap=(ROOT/roadmap_path).read_text(encoding="utf-8")
for marker in (f'<link rel="canonical" href="{roadmap_url}">', 'lang="hu"', 'id="adatjavitas"', 'id="tudasmegosztas"'):
    if marker not in roadmap:
        errors.append(f"public roadmap metadata or action missing: {marker}")
if roadmap_url not in sitemap:
    errors.append("public roadmap missing in sitemap")
for p in ("index.html","forrasok.html","szervezet.html",roadmap_path):
    text=(ROOT/p).read_text(encoding="utf-8")
    if "googletagmanager.com/gtag/js" in text or "gtag('config','G-MR6ZXXL5JQ')" in text:
        errors.append(f"non-consent analytics bootstrap present: {p}")
    if "ui.js" not in text:
        errors.append(f"shared consent/navigation controller missing: {p}")

home=(ROOT/"index.html").read_text(encoding="utf-8")
for token in ('id="szervezetek"','id="organizationCountry"','id="organizationType"','id="organizationSearch"','rel="alternate"','SearchAction'):
    if token not in home: errors.append(f"homepage organization/SEO layer missing: {token}")
world_js = (ROOT / "world.js").read_text(encoding="utf-8")
if '"#szervezetek":"countries/at/' in world_js:
    errors.append("homepage organization anchor is shadowed by legacy Austria redirect")
for token in ('addEventListener("load", decorateMap)', 'contentDocument?.readyState === "complete"', "decorateMap();"):
    if token not in world_js: errors.append(f"world map cached-SVG paint regression: missing {token}")
for token in ("bindEmbeddedPan", "pointerdown", "pointermove", "data-map-fullscreen"):
    if token not in world_js: errors.append(f"world map pan/fullscreen regression: missing {token}")

styles=(ROOT/"styles.css").read_text(encoding="utf-8")
for token in ("grid-auto-rows:1fr","-webkit-line-clamp:2","text-overflow:ellipsis","overflow-wrap:anywhere","map-fullscreen-fallback","72vh"):
    if token not in styles: errors.append(f"equal-cell/overflow policy missing from CSS: {token}")

human_audit=json.loads((ROOT/"data/human-language-audit.json").read_text(encoding="utf-8"))
if human_audit.get("findings"):
    errors.append(f"human-language audit still has {len(human_audit['findings'])} finding(s)")
ecosystem_audit=json.loads((ROOT/"data/ecosystem-quality-audit.json").read_text(encoding="utf-8"))
if ecosystem_audit.get("blockingIssues"):
    errors.append(f"ecosystem-quality audit still has {len(ecosystem_audit['blockingIssues'])} blocking issue(s)")

country_js = (ROOT / "country.js").read_text(encoding="utf-8")
for token in ("pointerdown", "pointermove", "pointerup", "pointercancel", "setPointerCapture", "scale", "translate3d", "data-country-map-reset", "data-map-fullscreen", "clamp", 'obj.contentDocument?.querySelector("svg")', "dorappCountryMapBound"):
    if token not in country_js: errors.append(f"country map pan/zoom regression: missing {token}")
map_generator = (ROOT / "scripts" / "generate_country_region_maps.py").read_text(encoding="utf-8")
for token in ('VERSION="5.1.2"', "longitude_wrap_start", "wrap_longitude", "offset_x=(width-content_width)/2", "offset_y=(height-content_height)/2"):
    if token not in map_generator: errors.append(f"country map projection regression: missing {token}")
for iso in ("at", "nl", "be", "us"):
    page = (ROOT / "countries" / iso / "index.html").read_text(encoding="utf-8")
    if 'country-map-viewport' not in page or 'data-country-map-zoom-in' not in page: errors.append(f"{iso}: shared country map controller markup missing")
    # The three regional atlases deliberately use the map-first layout.
    if iso in {"at", "nl", "us"}:
        hero_pos=page.find('class="hero country-hero"')
        map_pos=page.find('id="terkep"')
        search_pos=page.find('id="kereso"')
        if not (0 <= hero_pos < map_pos < search_pos):
            errors.append(f"{iso}: country introduction must be followed by the map before search")
    elif 'id="kereso"' in page and page.index('id="kereso"') > page.index('id="terkep"'):
        errors.append(f"{iso}: search must remain above map")

profile_report=audit_profile_surfaces(ROOT)
errors.extend(profile_report["errors"])
print(f'profile_surface_audit={profile_report["profile_html_files"]}; aliases={profile_report.get("compatibility_aliases",0)}; image_tags={profile_report.get("image_tags",0)}')

print(f"static_output organizations={len(org.get('organizations',[]))} education={len(edu.get('institutions',[]))} events={len(ev.get('events',[]))}")
if errors:
    print("\n".join("ERROR: "+x for x in errors))
    sys.exit(1)

#!/usr/bin/env python3
import json, html, re, subprocess, unicodedata
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree
import pycountry
from global_profile_schema import PUBLISHER
from umbrella_profiles import austria_scout_roster

from country_navigation import country_navigation, COUNTRY_MENU_VERSION

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = "https://www.diaszporaterkep.hu"
INDEXABLE = {"reviewed", "verified-zero"}
MAP_FIRST_COUNTRIES = {"at", "nl", "us"}
COUNTRY_ASSET_VERSION = "20261020-event-card-2"

def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def esc(value):
    return html.escape(str(value or ""), quote=True)

def normalized(value):
    text=unicodedata.normalize("NFKD",str(value or "")).encode("ascii","ignore").decode("ascii").lower()
    return " ".join(text.replace("_"," ").replace("-"," ").split())

def human_type(value):
    raw=str(value or "").strip()
    key=normalized(raw)
    rules=(
        (("egyhaz","church","parish","mission"),"Egyház"),
        (("cserkesz","scout"),"Cserkészet"),
        (("media","radio","newspaper","magazine"),"Média"),
        (("neptanc","folk dance","hagyomany"),"Hagyományőrzés"),
        (("iskola","school","education","ovoda","kindergarten","bolcsode","university"),"Oktatás"),
        (("kultura","cultural","theatre","szinhaz","music","zene","choir","enekkar"),"Kultúra"),
        (("business","professional","kamara","gazdasag"),"Szakmai / gazdasági"),
    )
    for needles,label in rules:
        if any(needle in key for needle in needles): return label
    return "Közösség" if raw else "Szervezet"

def country_data(iso):
    base = DATA / "countries" / iso
    org_data = read(base / "organizations.json", {"organizations":[]})
    edu_data = read(base / "education.json", {"institutions":[]})
    event_data = read(base / "events.json", {"events":[]})
    orgs = org_data.get("organizations", org_data.get("items", []))
    edus = edu_data.get("institutions", edu_data.get("education", edu_data.get("items", [])))
    events = event_data.get("events", event_data.get("items", []))
    divisions = org_data.get("states") or org_data.get("regions") or []
    if not divisions:
        try:
            if iso.lower()=="es":
                divisions = [
                    {"id":"andalucia","name":"Andalúzia","mapRegions":["Almería","Cádiz","Córdoba","Granada","Huelva","Jaén","Málaga","Sevilla"],"mapLabel":"Sevilla"},
                    {"id":"aragon","name":"Aragónia","mapRegions":["Huesca","Teruel","Zaragoza"],"mapLabel":"Zaragoza"},
                    {"id":"asturias","name":"Asztúria","mapRegions":["Asturias"],"mapLabel":"Asturias"},
                    {"id":"baleares","name":"Baleár-szigetek","mapRegions":["Baleares"],"mapLabel":"Baleares"},
                    {"id":"canarias","name":"Kanári-szigetek","mapRegions":["Las Palmas","Santa Cruz de Tenerife"],"mapLabel":"Santa Cruz de Tenerife"},
                    {"id":"cantabria","name":"Kantábria","mapRegions":["Cantabria"],"mapLabel":"Cantabria"},
                    {"id":"castilla-la-mancha","name":"Kasztília–La Mancha","mapRegions":["Albacete","Ciudad Real","Cuenca","Guadalajara","Toledo"],"mapLabel":"Toledo"},
                    {"id":"castilla-y-leon","name":"Kasztília és León","mapRegions":["Ávila","Burgos","León","Palencia","Salamanca","Segovia","Soria","Valladolid","Zamora"],"mapLabel":"Valladolid"},
                    {"id":"cataluna","name":"Katalónia","mapRegions":["Barcelona","Gerona","Lérida","Tarragona"],"mapLabel":"Barcelona"},
                    {"id":"ceuta","name":"Ceuta","mapRegions":["Ceuta"],"mapLabel":"Ceuta"},
                    {"id":"extremadura","name":"Extremadura","mapRegions":["Badajoz","Cáceres"],"mapLabel":"Badajoz"},
                    {"id":"galicia","name":"Galícia","mapRegions":["La Coruña","Lugo","Orense","Pontevedra"],"mapLabel":"La Coruña"},
                    {"id":"madrid","name":"Madrid","mapRegions":["Madrid"],"mapLabel":"Madrid"},
                    {"id":"melilla","name":"Melilla","mapRegions":["Melilla"],"mapLabel":"Melilla"},
                    {"id":"murcia","name":"Murcia","mapRegions":["Murcia"],"mapLabel":"Murcia"},
                    {"id":"navarra","name":"Navarra","mapRegions":["Navarra"],"mapLabel":"Navarra"},
                    {"id":"pais-vasco","name":"Baszkföld","mapRegions":["Álava","Bizkaia","Gipuzkoa"],"mapLabel":"Bizkaia"},
                    {"id":"rioja","name":"La Rioja","mapRegions":["La Rioja"],"mapLabel":"La Rioja"},
                    {"id":"valencia","name":"Valenciai Közösség","mapRegions":["Alicante","Castellón","Valencia"],"mapLabel":"Valencia"},
                ]
            else:
                divisions = [{"id": s.name, "name": s.name, "code": s.code} for s in sorted(pycountry.subdivisions.get(country_code=iso.upper()), key=lambda x: x.name)]
        except Exception:
            divisions = []
    if iso == "us":
        # These US territories have separate DÖR country routes. The state
        # atlas represents the 50 states and the federal district only.
        outlying = {subdivision.name for subdivision in pycountry.subdivisions.get(country_code="US")
                    if subdivision.type == "Outlying area"}
        divisions = [d for d in divisions if d.get("id") not in outlying]
    if iso == "nl":
        # Aruba, Curaçao and Sint Maarten have separate DORAPP country routes.
        constituent_countries = {"Aruba", "Curaçao", "Sint Maarten"}
        map_aliases = {"Fryslân": ["Fryslân", "Friesland"], "Friesland": ["Friesland", "Fryslân"],
                       "Sint Eustatius": ["Sint Eustatius", "St. Eustatius"]}
        divisions = [
            {**d, "mapRegions":map_aliases.get(d["id"],[d["id"]])}
            for d in divisions if d.get("id") not in constituent_countries
        ]
    names = {str(x.get("id")): str(x.get("name") or x.get("label") or x.get("id")) for x in divisions if x.get("id")}
    return org_data, orgs, edus, events, divisions, names

def region_key(item):
    return str(item.get("region") or item.get("state") or ("Országos" if item.get("scope") == "national" else "") or "Régió nélkül")

def region_label(key, names):
    return names.get(key, key)

def counts_by_region(orgs):
    out={}
    for o in orgs:
        if o.get("entityClass") == "activity":
            continue
        key=region_key(o)
        if key and key!="Régió nélkül":
            out[key]=out.get(key,0)+1
    return out

def region_inventory(divisions, orgs, edus, events, names):
    ordered=[]
    seen=set()
    for d in divisions:
        key=str(d.get("id") or "")
        if key and key not in seen:
            label=str(d.get("name") or d.get("label") or key)
            map_name=str(d.get("mapName") or d.get("de") or d.get("en") or label)
            ordered.append((key, label, map_name, d.get("mapRegions") or [map_name], d.get("mapLabel") or map_name))
            seen.add(key)
    discovered=set()
    for x in [*orgs,*edus,*events]:
        key=region_key(x)
        if key and key not in {"Régió nélkül","Országos"} and key not in seen:
            discovered.add(key)
    for key in sorted(discovered, key=lambda x: region_label(x,names).casefold()):
        label=region_label(key,names)
        ordered.append((key,label,label,[label],label))
        seen.add(key)
    return ordered

def inline_netherlands_map(svg, regions, counts, label):
    # A shared geographical extent made the Netherlands tiny in one corner
    # because the three Caribbean municipalities are thousands of km away.
    # Fit mainland geometry separately; preserve Caribbean geometry as insets.
    source = ElementTree.parse(svg).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    coords = re.compile(r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)")
    count_by_name = {
        normalized(alias): counts.get(key, 0)
        for key, _, _, aliases, _ in regions for alias in aliases
    }
    canonical_name = {normalized(alias): map_name for _, _, map_name, aliases, _ in regions for alias in aliases}
    islands = {"bonaire": (12, "Bonaire"), "saba": (198, "Saba"), "st. eustatius": (384, "Sint Eustatius"),
               "sint eustatius": (384, "Sint Eustatius")}
    shapes = [(p.get("data-region", ""), p.get("d", "")) for p in source.iter(ns + "path")]
    shapes = [(n, d) for n, d in shapes if normalized(n) in count_by_name and coords.search(d)]
    def fit(ds, box):
        xy = [(float(m[0]), float(m[1])) for d in ds for m in coords.findall(d)]
        xs, ys = zip(*xy)
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        x, y, w, h = box
        scale = min(w / max(x1-x0, .001), h / max(y1-y0, .001))
        tx, ty = x + (w - (x1-x0)*scale)/2, y + (h - (y1-y0)*scale)/2
        return lambda m: f"{tx + (float(m[1])-x0)*scale:.2f},{ty + (float(m[2])-y0)*scale:.2f}"
    mainland = [d for n, d in shapes if n.casefold() not in islands]
    if not mainland:
        return ""
    transform_main = fit(mainland, (16, 8, 528, 326))
    children = []
    for name, d in shapes:
        island = islands.get(name.casefold())
        if island:
            x, caption = island
            children.append(f'<rect x="{x}" y="352" width="164" height="76" rx="8" fill="#faf8f2" stroke="#ccc5b7" aria-hidden="true"></rect>'
                            f'<text x="{x+84}" y="418" text-anchor="middle" font-family="system-ui,sans-serif" font-size="16" fill="#183f35" stroke="none" aria-hidden="true">{esc(caption)}</text>')
            transform = fit([d], (x+61, 357, 44, 44))
        else:
            transform = transform_main
        fill = "#a8c0aa" if count_by_name[normalized(name)] else "#e9e5db"
        children.append(f'<path data-region="{esc(canonical_name[normalized(name)])}" fill="{fill}" d="{esc(coords.sub(transform,d))}"></path>')
    return (
        f'<svg id="countrySubdivisionMap" class="country-subdivision-map" role="group" '
        f'aria-label="{esc(label)}" viewBox="0 0 560 440" preserveAspectRatio="xMidYMid meet">'
        '<g stroke="#52715f" stroke-width="1.75" stroke-linejoin="round">'
        + "".join(children) + '</g></svg>'
    )



def inline_us_map(svg, regions, counts, label):
    # The source fits the Aleutians, Hawaii and the mainland to one extent.
    # Give the contiguous states the main view and keep both other states as
    # labelled, independently scaled insets. Keep standard region IDs.
    source = ElementTree.parse(svg).getroot()
    paths = {p.get("data-region"):p.get("d","") for p in source.iter("{http://www.w3.org/2000/svg}path")}
    coord = re.compile(r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)")
    insets = {"Alaska": ((28, 330, 210, 77), "Alaszka"), "Hawaii": ((260, 331, 185, 75), "Hawaii")}
    def fit(ds, box):
        pts = [(float(x),float(y)) for d in ds for x,y in coord.findall(d)]
        xs, ys = zip(*pts)
        left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
        x,y,w,h = box
        scale = min(w/(right-left), h/(bottom-top))
        return lambda a,b: (round(x+(w-(right-left)*scale)/2+(a-left)*scale,1),
                            round(y+(h-(bottom-top)*scale)/2+(b-top)*scale,1))
    mainland_fit = fit((d for n,d in paths.items() if n not in insets), (15, 8, 630, 300))
    parts = []
    for name, (box, caption) in insets.items():
        x,y,w,h=box
        parts.append(f'<rect x="{x-9}" y="{y-5}" width="{w+18}" height="{h+28}" rx="7" fill="#faf8f2" stroke="#ccc5b7" aria-hidden="true"></rect>'
                     f'<text x="{x+w/2}" y="{y+h+17}" text-anchor="middle" font-family="system-ui,sans-serif" font-size="15" fill="#183f35" stroke="none" aria-hidden="true">{caption}</text>')
    region_keys = {normalized(n):k for k,_,_,names,_ in regions for n in names}
    for name,d in paths.items():
        key = region_keys.get(normalized(name))
        if not key:
            continue
        project = fit([d], insets[name][0]) if name in insets else mainland_fit
        rings = []
        for raw in d.split(" Z"):
            points = [project(float(x),float(y)) for x,y in coord.findall(raw)]
            compact = [xy for i,xy in enumerate(points) if not i or points[i-1]!=xy]
            if len(set(compact))<3:
                continue
            rings.append("M"+" ".join(f"{x:g},{y:g}" for x,y in compact)+"Z")
        fill = "#a8c0aa" if counts.get(key,0) else "#e9e5db"
        parts.append(f'<path data-region="{esc(name)}" fill="{fill}" d="{" ".join(rings)}"></path>')
    return (f'<svg id="countrySubdivisionMap" class="country-subdivision-map" role="group" '
            f'aria-label="{esc(label)}" viewBox="0 0 660 444" preserveAspectRatio="xMidYMid meet">'
            '<g stroke="#52715f" stroke-width="1.25" stroke-linejoin="round">'
            + "".join(parts) + "</g></svg>")

def map_html(iso, regions, counts):
    if not regions:
        return '<div class="country-map-shell"><div class="country-map-board"><div class="empty">Ehhez az országhoz / területhez nincs külön első szintű közigazgatási felosztás rögzítve.</div></div><div class="country-map-legend"><span>Önálló admin-1 egység nélkül.</span></div></div>'
    buttons="".join(
        f'<button class="country-region-button" type="button" data-region="{esc(key)}" data-map-region="{esc(map_name)}" data-map-regions="{esc("|".join(map_regions))}" data-map-label="{esc(map_label)}"><span>{esc(label)}</span><b class="map-count">{counts.get(key,0)}</b></button>'
        for key,label,map_name,map_regions,map_label in regions
    )
    svg=ROOT/"assets"/"maps"/f"{iso}.svg"
    map_label = {"at":"Ausztria tartományi térképe", "nl":"Hollandia területi térképe","us":"Az Egyesült Államok tagállamainak térképe"}.get(iso,f"{iso.upper()} tartományi térképe")
    map_surface = (inline_netherlands_map(svg, regions, counts, map_label) if iso == "nl" and svg.exists() else
                   inline_us_map(svg, regions, counts, map_label) if iso == "us" and svg.exists() else
                   f'<object id="countrySubdivisionMap" class="country-subdivision-map" data="../../assets/maps/{esc(iso)}.svg" type="image/svg+xml" aria-label="{esc(map_label)}"></object>')
    actual=(f'<div class="country-map-interactive"><div class="country-map-toolbar" aria-label="Térkép nagyítása"><button type="button" data-country-map-zoom-out aria-label="Kicsinyítés">−</button><button type="button" data-country-map-zoom-in aria-label="Nagyítás">+</button><button type="button" data-country-map-reset aria-label="Térkép alaphelyzet">↺</button><span data-country-map-status aria-live="polite">100%</span></div><div class="country-map-viewport">{map_surface}</div></div>' if svg.exists() else '')
    legend = ("A szám a nyilvántartott közösségek, programszervezők és magyar szolgáltatást nyújtó osztrák intézmények adatlapjait együtt mutatja. A rendszeres foglalkozások nem számítanak külön."
              if iso == "at" else "A szám az ellenőrzött civil és hivatalos magyar szervezetek együttes darabszáma.")
    if iso == "nl":
        legend = "A szám a területhez rendelt szervezeti és intézményi adatlapok számát mutatja. Bonaire, Saba és Sint Eustatius külön betéten látható; a külön országoldallal rendelkező karibi területek a világtérképről érhetők el."
    if iso == "us":
        legend = "A szám a tagállamhoz vagy Washington, D.C.-hez rendelt szervezeti és intézményi adatlapokat jelzi. Alaszka és Hawaii külön betéten látható."
    return (
        '<div class="country-map-shell">'
        + actual +
        f'<div class="country-map-board country-map-{esc(iso)}" aria-label="Tartományok / első szintű közigazgatási egységek">{buttons}</div>'
        f'<div class="country-map-legend"><span><i></i> {legend}</span><span>Határgeometria: Natural Earth Admin 1.</span></div>'
        '</div>'
    )

def country_research_html(org_data):
    leads=org_data.get("researchLeads") or []
    sources=org_data.get("discoverySources") or []
    coverage=org_data.get("researchCoverage") or []
    if not (leads or sources or coverage or org_data.get("researchMethodology")):
        return ""
    lead_html="".join(
        f'<article class="card research-lead"><div class="meta">{esc(x.get("city") or x.get("region") or "országos")} · További ellenőrzés szükséges</div><h3>{esc(x.get("name"))}</h3><p>{esc(x.get("reason"))}</p><div class="links">{(f"<a href=\"{esc(x.get('url'))}\" target=\"_blank\" rel=\"noopener external\">Közösségi hivatkozás</a>" if x.get("url") else "")}<a href="{esc(x.get("sourceUrl"))}" target="_blank" rel="noopener external">Ellenőrzési forrás</a></div></article>'
        for x in leads
    )
    source_html="".join(
        f'<li><a href="{esc(x.get("url"))}" target="_blank" rel="noopener external">{esc(x.get("label") or x.get("url"))}</a>{(f" — {esc(x.get('scope'))}" if x.get("scope") else "")}</li>'
        for x in sources if x.get("url")
    )
    coverage_html="".join(
        f'<li><strong>{esc(x.get("name") or x.get("region"))}:</strong> {esc(x.get("status"))}</li>'
        for x in coverage
    )
    return (
        '<section id="forrasok" class="section"><div class="wrap">'
        '<div class="section-head"><div><div class="eyebrow">Átláthatóság</div><h2>Források és kutatási állapot</h2>'
        f'<p>{esc(org_data.get("researchMethodology") or "Forrásjegyzék és az ellenőrzés állapota.")}</p></div></div>'
        '<div class="trust-grid"><div><h3>Területi lefedettség</h3><ul class="source-list">'+coverage_html+'</ul></div>'
        '<div><h3>Kutatási források</h3><ul class="source-list">'+source_html+'</ul></div></div>'
        +('<h3 class="research-leads-title">Ellenőrzésre váró közösségi nyomok</h3><div class="cards research-leads">'+lead_html+'</div>' if lead_html else '')
        +'</div></section>'
    )

def us_research_context(org_data):
    completion=read(DATA/"countries"/"us"/"research-completion.json",{})
    labels={"national":"Országos hálózatok", "Northeast":"Északkelet", "Midwest":"Középnyugat",
            "West-Southwest":"Nyugat és Délnyugat", "Southeast":"Délkelet",
            "Washington-DC-area":"Washington, D.C. és térsége"}
    coverage=[{"name":labels[r["region"]], "status":
               f'Országos forráskeresési kör: {r["lastPass"]}.' if r["region"]=="national"
               else f'Területi forráskeresési kör: {r["lastPass"]}.'}
              for r in completion.get("regionalCoverage",[]) if r.get("region") in labels and r.get("lastPass")]
    return {**org_data,
            "researchMethodology":"Az országos és területi forráskeresés nem teljes népszámlálás. A térképen a nulla csak azt jelenti, hogy az adott helyen jelenleg nincs közzétett szervezeti adatlap. A konkrét adatok forrását az egyes adatlapokon találod.",
            "researchCoverage":coverage,
            "discoverySources":[
                {"label":"Hungarian American Coalition – tagszervezetek","url":"https://hacusa.org/member-organizations/"},
                {"label":"Magyarország Nagykövetsége, Washington","url":"https://washington.mfa.gov.hu/"},
                {"label":"Külföldi Magyar Cserkészszövetség","url":"https://www.kmcssz.org/"},
            ]}


def org_cards(orgs, names, iso=""):
    rows=[o for o in orgs if o.get("entityClass")!="activity" and o.get("id") and o.get("name")]
    if not rows:
        return '<div id="countryOrgGrid" class="cards"></div><div id="countryOrgEmpty" class="empty">Jelenleg nincs publikálható, ellenőrzött szervezeti rekord.</div>'
    def one(o):
        socials=[]
        for label,key in (("Weboldal","website"),("Facebook","facebook"),("Instagram","instagram"),("YouTube","youtube"),("LinkedIn","linkedin")):
            if o.get(key): socials.append(f'<a href="{esc(o.get(key))}" target="_blank" rel="noopener external">{label}</a>')
        for ch in o.get("publicChannels") or []:
            if ch.get("url"):
                socials.append(f'<a href="{esc(ch.get("url"))}" target="_blank" rel="noopener external">{esc(ch.get("label") or ch.get("platform") or "Közösségi oldal")}</a>')
        calendars=[x for x in (o.get("calendarSources") or []) if x.get("url")]
        auto=sum(1 for x in calendars if x.get("ingestEvents"))
        calendar_note=""
        if calendars:
            calendar_note=f'<p class="site-status"><strong>Programforrás:</strong> {len(calendars)} ellenőrzött forrás' + (f' · {auto} automatikus' if auto else '') + '</p>'
        return (
            f'<article class="card country-org-card" data-org-id="{esc(o.get("id"))}" data-region="{esc(region_key(o))}">'
            f'<div class="meta" title="{esc(o.get("type") or "szervezet")}">{esc(region_label(region_key(o),names))} · {esc(o.get("city") or "országos")} · {esc(human_type(o.get("type")))}</div>'
            f'<h3>{esc(o.get("name"))}</h3>'
            f'<p>{esc(o.get("summary") or o.get("intro") or "Ellenőrzött magyar diaszpóra-szervezet.")}</p>'
            f'{calendar_note}<div class="links"><a href="organizations/{esc(o.get("id"))}.html">Teljes adatlap →</a>{"".join(socials[:3])}</div>'
            '</article>'
        )
    if iso in MAP_FIRST_COUNTRIES:
        # Match country.js before hydration, including Hungarian accents and digraphs.
        order = subprocess.run(
            ["node", "-e", """
const names = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const collator = new Intl.Collator("hu", {sensitivity: "base"});
process.stdout.write(JSON.stringify(names.map((_, i) => i)
    .sort((a, b) => collator.compare(names[a], names[b]))));
"""],
            input=json.dumps([str(o["name"]) for o in rows]),
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        rows = [rows[i] for i in json.loads(order.stdout)]
    else:
        rows = sorted(rows, key=lambda x: str(x.get("name", "")).casefold())
    return '<div id="countryOrgGrid" class="cards">'+ "".join(one(o) for o in rows) +'</div><div id="countryOrgEmpty" class="empty" hidden>Nincs a szűrésnek megfelelő szervezet.</div>'

def edu_cards(edus, names):
    rows=[e for e in edus if e.get("id") and e.get("name")]
    return '<div id="countryEducationGrid" class="cards">'+"".join(
        f'<article class="card" data-region="{esc(region_key(e))}"><div class="meta" title="{esc(e.get("type") or "oktatás")}">{esc(region_label(region_key(e),names))} · {esc(e.get("city") or "")} · Oktatás</div><h3>{esc(e.get("name"))}</h3><p>{esc(e.get("summary") or e.get("intro") or "Magyar oktatási lehetőség.")}</p><div class="links"><a href="education/{esc(e.get("id"))}.html">Teljes adatlap →</a>{(f"""<a href="{esc(e.get("website"))}" target="_blank" rel="noopener external">Weboldal</a>""" if e.get("website") else "")}</div></article>'
        for e in sorted(rows,key=lambda x:str(x.get("name","")).casefold())
    )+'</div><div id="countryEducationEmpty" class="empty" hidden>Nincs a szűrésnek megfelelő oktatási rekord.</div>'

def event_cards(events, names):
    rows=[e for e in events if e.get("id") and (e.get("name") or e.get("title"))]
    definitions={x.get("id"):x.get("label") for x in (read(DATA/"events.json",{}).get("programCategoryDefinitions") or []) if x.get("id")}
    def one(e):
        title=e.get("name") or e.get("title") or ""
        detail=f'events/{esc(e.get("id"))}.html'
        categories=e.get("programCategories") or e.get("categories") or []
        if isinstance(categories,str): categories=[categories]
        labels=[definitions.get(str(value),str(value).replace("_"," ").replace("-"," ")) for value in categories]
        if not labels and categories:
            labels=[str(value).replace("_"," ").replace("-"," ") for value in categories]
        category=" · ".join(labels) or "Magyar közösségi program"
        start=e.get("startDate") or e.get("date")
        display_date=str(start or "")
        if start:
            try:
                parsed=datetime.fromisoformat(str(start).replace("Z","+00:00"))
                display_date=f"{parsed.year}. {parsed.month:02d}. {parsed.day:02d}." + (f" {parsed.hour:02d}:{parsed.minute:02d}" if "T" in str(start) else "")
            except (TypeError,ValueError):
                pass
        date_text=f'<time class="event-card-date" datetime="{esc(start)}">{esc(display_date)}</time>' if start else ""
        end=e.get("endDate")
        if start and end and str(end)[:10]>str(start)[:10]:
            try:
                parsed_end=datetime.fromisoformat(str(end).replace("Z","+00:00"))
                until=f"{parsed_end.year}. {parsed_end.month:02d}. {parsed_end.day:02d}."
                if "T" in str(end):
                    until+=f" {parsed_end.hour:02d}:{parsed_end.minute:02d}"
                date_text=f'<div class="event-card-date-range">{date_text} – <time class="event-card-date" datetime="{esc(end)}">{esc(until)}</time></div>'
            except (TypeError,ValueError):
                pass
        location=" · ".join(str(value) for value in (e.get("venue"),e.get("city")) if value)
        organizer=e.get("organizer")
        description=e.get("description") or e.get("summary")
        description_html=f'<p class="event-card-description">{esc(description)}</p>' if description else ""
        meta_parts=[]
        if location: meta_parts.append(f'<span><strong>Helyszín:</strong> {esc(location)}</span>')
        if organizer: meta_parts.append(f'<span><strong>Szervező:</strong> {esc(organizer)}</span>')
        meta=f'<p class="event-card-meta">{"".join(meta_parts)}</p>' if meta_parts else ""
        source=e.get("sourceUrl")
        source_link=(f'<a class="event-card-source" href="{esc(source)}" target="_blank" rel="noopener external" aria-label="Eredeti forrás: {esc(title)}">Eredeti forrás</a>' if source else "")
        return (f'<article class="event event-directory-card" data-region="{esc(region_key(e))}">'
                f'<a class="event-card-main" href="{detail}">'
                f'<span class="event-card-category">{esc(category)}</span><h3>{esc(title)}</h3>{date_text}'
                f'{meta}{description_html}'
                '<span class="event-card-action">Program adatlap →</span></a>'
                f'{source_link}</article>')
    return '<div id="countryEventGrid" class="event-grid">'+"".join(
        one(e) for e in sorted(rows,key=lambda x:str(x.get("startDate") or x.get("date") or ""))
    )+'</div><div id="countryEventEmpty" class="empty" hidden>Nincs a szűrésnek megfelelő közelgő program.</div>'

def search_html(name):
    return f'''<section id="kereso" tabindex="-1" class="section directory-search"><div class="wrap">
      <div class="section-head"><div><div class="eyebrow">Országos kereső</div><h2>Közösségek és programok</h2><p>Keress magyar szervezeteket, oktatási lehetőségeket és közelgő programokat. Ha kiválasztasz egy programot, a kereső azt és a kapcsolt szervezőt mutatja.</p></div></div>
      <div class="directory-search-grid country-directory-search-grid">
        <label>Tartomány / régió<select id="countryRegion"><option value="">Minden tartomány / régió</option></select></label>
        <label>Város<select id="countryCity"><option value="">Minden város</option></select></label>
        <label>Szervezet<select id="countryOrganization"><option value="">Minden szervezet</option></select></label>
        <label>Tevékenység<select id="countryActivity"><option value="">Minden tevékenység</option></select></label>
        <label>Program<select id="countryProgram"><option value="">Minden program</option></select></label>
        <label>Nyilvános elérhetőség<input id="countryContact" type="search" autocomplete="off" placeholder="Kapcsolattartó, e-mail vagy telefon"></label>
        <label>Cím / helyszín<input id="countryAddress" type="search" autocomplete="off" placeholder="Utca, helyszín vagy cím"></label>
        <label class="directory-query">Szabad keresés<input id="countryQuery" type="search" autocomplete="off" placeholder="Szervezet, közösség, tevékenység, program…"></label>
        <button id="countryReset" class="directory-reset" type="button">Szűrők törlése</button>
      </div>
      <div id="countryDirectoryCount" class="result-count" aria-live="polite"></div>
      <div id="countryDirectoryResults" class="directory-results"></div>
    </div></section>'''

def burgenland_service_guide(iso):
    if iso != "at":
        return ""
    doc = read(DATA/"at-burgenland-service-guide.json", {})
    if not doc.get("cards"):
        return ""
    def link(row):
        return f'<li><a href="{esc(row["url"])}">{esc(row["label"])}</a></li>'
    cards = "".join(
        f'<article class="card" id="{esc(card["id"])}"><p class="meta">{esc(card["kind"])}</p>'
        f'<h3>{esc(card["title"])}</h3><p>{esc(card["description"])}</p>'
        f'<ul class="source-list">{"".join(map(link,card["links"]))}</ul></article>'
        for card in doc["cards"]
    )
    return (f'<section id="burgenland-szolgaltatasok" class="section" aria-labelledby="burgenland-guide-title"><div class="wrap">'
        f'<div class="section-head"><div><div class="eyebrow">Burgenland</div><h2 id="burgenland-guide-title">Magyar nyelvű szolgáltatások és segédanyagok</h2>'
        f'<p>Hol intézhetsz ügyet magyarul, merre indulhatsz el, és milyen helyi anyagokat olvashatsz. Ezek nem szervezeti adatlapok vagy közelgő események.</p>'
        f'<p><small>Ellenőrizve: <time datetime="{esc(doc["checkedAt"])}">{esc(doc["checkedAt"])}</time></small></p></div></div>'
        f'<div class="event-grid">{cards}</div></div></section>')

registry=read(DATA/"global.json",{"countries":[]})
for country in registry.get("countries",[]):
    iso=country["iso2"]
    out=ROOT/"countries"/iso
    out.mkdir(parents=True,exist_ok=True)
    names=country.get("name",{})
    name=names.get("hu") or names.get("en") or iso.upper()
    status=country.get("researchStatus","unresearched")
    counts=country.get("counts",{})
    org_doc,orgs,edus,events,divisions,division_names=country_data(iso)
    has_data=bool(orgs or edus or events)
    regions=region_inventory(divisions,orgs,edus,events,division_names)
    region_counts=counts_by_region(orgs)
    indexable=status in INDEXABLE
    robots="index,follow" if indexable else "noindex,follow"

    map_description = ("Válassz tartományt. A szám a nyilvántartott közösségi és intézményi adatlapokat mutatja, nem a teljes helyi magyar közösségi életet."
                       if iso == "at" else "Válassz tartományt / első szintű régiót. A szám mutatja, hány ellenőrzött magyar szervezetet tartunk nyilván ott.")
    if iso == "nl":
        map_description = "Válassz tartományt vagy különleges önkormányzatot. A szám az adott területhez rendelt szervezeti és intézményi adatlapokat jelzi. Az országos közösségeket az Egész ország nézetben találod."
    if iso == "us":
        map_description = "Válassz tagállamot vagy Washington, D.C.-t. A szám az adott területhez rendelt közösségi és intézményi adatlapokat jelzi, nem a teljes helyi magyar közösséget."
    map_heading = {"at":"Ausztria tartományai", "nl":"Hollandia területi térképe", "us":"Az Egyesült Államok tagállamai"}.get(iso,"Hol keresel?")
    directory_order = " Név szerint, A–Z sorrendben." if iso in MAP_FIRST_COUNTRIES else ""
    hero_links = ('<div class="hero-actions"><a class="btn primary" href="#terkep">Ausztria térképe</a>'
                  '<a class="btn" href="#kozossegek">Szervezetek A–Z</a></div>') if iso == "at" else ""
    if iso == "nl":
        hero_links = ('<div class="hero-actions"><a class="btn primary" href="#terkep">Hollandia térképe</a>'
                      '<a class="btn" href="#kereso">Keresés Hollandiában</a>'
                      '<a class="btn" href="#kozossegek">Szervezetek A–Z</a></div>')
    if iso == "us":
        hero_links = ('<div class="hero-actions"><a class="btn primary" href="#terkep">Az USA térképe</a>'
                      '<a class="btn" href="#kereso">Keresés az USA-ban</a>'
                      '<a class="btn" href="#kozossegek">Szervezetek A–Z</a></div>')
    province_guide_link = ('<p><a href="#burgenland-szolgaltatasok">Magyar ügyintézés és helyi útmutatók Burgenlandban</a></p>'
                           if iso == "at" else "")
    if True:  # All registry countries receive a consistent country directory.
        status_banner="" if indexable else '<div class="country-status-banner"><strong>Az ország adatbázisa még épül.</strong> ' + ('A közzétett adatlapokon megtalálod az egyes forrásokat. További közösségeket is keresünk.' if has_data else 'Még nincs közzétett adatlap. Ha ismersz helyi magyar közösséget, <a href="/bekuldes/">küldd el a honlapját</a>.') + '</div>'
        map_section=(f'<section id="terkep" tabindex="-1" class="section"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Területi térkép</div><h2>{map_heading}</h2><p>{map_description}</p></div><button id="countryAllRegions" class="text-btn" type="button">Egész ország</button></div>{map_html(iso,regions,region_counts)}<div id="countryMapSummary" class="state-summary" aria-live="polite"></div>{province_guide_link}</div></section>')
        search_section=search_html(name)
        body_sections=(
            status_banner+
            (map_section+search_section if iso in MAP_FIRST_COUNTRIES else search_section+map_section)+
            f'<section id="kozossegek" tabindex="-1" class="section muted"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Közösségek</div><h2>Szervezetek és közösségek</h2><p>Ellenőrzött bemutatkozások, közvetlen szervezeti adatlapok és hivatalos elérhetőségek.{directory_order}</p></div></div><div id="countryOrgCount" class="result-count"></div>{org_cards(orgs,division_names,iso)}</div></section>'+
            f'<section id="oktatas" tabindex="-1" class="section"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Magyar oktatás</div><h2>Oktatási lehetőségek</h2><p>Magyar iskolák, óvodák, hétvégi és online oktatási lehetőségek ellenőrzött forrásokból.</p></div></div><div id="countryEducationCount" class="result-count"></div>{edu_cards(edus,division_names)}</div></section>'+
            f'<section id="programok" tabindex="-1" class="section muted"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Programnaptár</div><h2>Közelgő programok</h2><p>Csak ellenőrzött dátummal, magyar vonatkozással és forráshivatkozással rendelkező program jelenik meg.</p></div></div><div id="countryEventCount" class="result-count"></div>{event_cards(events,division_names)}</div></section>'+
            burgenland_service_guide(iso)+
            (austria_scout_roster(org_doc) if iso == "at" else "")+
            country_research_html(us_research_context(org_doc) if iso == "us" else org_doc)
        )
    else:
        body_sections=(
            '<div class="country-status-banner"><strong>Az ország kutatása még nem jutott el publikálható szervezeti rekordig.</strong> A térkép első szintű közigazgatási egységei már böngészhetők, a szervezetszám ezért jelenleg 0 lehet.</div>'+
            f'<section id="terkep" tabindex="-1" class="section"><div class="wrap"><div class="section-head"><div><div class="eyebrow">Területi térkép</div><h2>Első szintű közigazgatási egységek.</h2><p>A kutatás előkészített területi váza. A szervezetszám csak ellenőrzött rekordból nőhet.</p></div></div>{map_html(iso,regions,region_counts)}<div id="countryMapSummary" class="state-summary">{sum(region_counts.values())} ellenőrzött szervezet.</div><p><a class="btn" href="../../">Vissza a világtérképhez</a></p></div></section>'
        )

    title_name=name if iso!="es" or names.get("hu") else "Spanyolország"
    title=f"Magyar közösségek – {title_name} | DORAPP"
    canonical=f"{BASE}/countries/{iso}/"
    description=f"{title_name} magyar szervezeteinek, közösségeinek, oktatásának és programjainak forrásalapú DORAPP országoldala."
    modified=country.get("lastBroadVerifiedAt") or country.get("lastResearchAttemptAt")
    item_urls=[f"{canonical}organizations/{o.get('id')}.html" for o in orgs if o.get("id") and o.get("entityClass")!="activity"]
    schema={"@context":"https://schema.org","@type":"CollectionPage","@id":canonical+"#page","name":title,"description":description,"url":canonical,"inLanguage":"hu","dateModified":modified,"isPartOf":{"@id":BASE+"/#website"},"publisher":PUBLISHER,"about":{"@type":"Country","name":names.get("en") or name},"mainEntity":{"@type":"ItemList","numberOfItems":len(item_urls),"itemListElement":[{"@type":"ListItem","position":i+1,"url":u} for i,u in enumerate(item_urls)]}}
    country_css_version="20261214-at-map-1" if iso == "at" else COUNTRY_ASSET_VERSION
    country_js_version="20261214-at-map-1" if iso == "at" else "20261211-global-directory-1"
    if iso == "nl":
        country_css_version = country_js_version = "20261215-nl-map-2"
    if iso == "us":
        country_css_version = country_js_version = "20261217-us-atlas-1"
    country_css_version += "-audit-20261217"
    country_design_version = COUNTRY_MENU_VERSION + ("-at-offscreen-20261228" if iso == "at" else "")
    country_js_version += "-suggestions-20261217"
    if iso == "nl":
        country_js_version += "-nl-aliases-1"
    if events:
        country_js_version += "-event-month"
    directory_label = "nyilvántartott közösségi és intézményi adatlap" if iso in MAP_FIRST_COUNTRIES else "ellenőrzött szervezet"
    education_label = "oktatási lehetőség" if iso in MAP_FIRST_COUNTRIES else "oktatási rekord"
    research_label = "Országos áttekintés készült; a címtár folyamatosan bővül" if iso == "at" and status == "reviewed" else esc(status)
    if iso == "nl" and status == "reviewed":
        research_label = "A 2026. október 1-jei országos áttekintés után az adatlapok ellenőrzése és bővítése folytatódik"
    if iso == "us" and status == "reviewed":
        research_label = "Országos forráskeresés készült; a helyi adatlapok ellenőrzése és bővítése folytatódik"
    doc=f'''<!doctype html><html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><link rel="icon" href="../../favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml"><title>{esc(title)}</title><meta name="description" content="{esc(description)}"><meta name="author" content="DÖR szerkesztősége · UKKV Wien"><meta name="robots" content="{robots}"><link rel="canonical" href="{canonical}"><link rel="alternate" type="text/plain" href="../../llms.txt" title="LLM információ"><meta property="og:type" content="website"><meta property="og:site_name" content="DORAPP"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{canonical}"><meta name="twitter:card" content="summary"><link rel="stylesheet" href="../../styles.css?v={country_css_version}"><link rel="stylesheet" href="/design-editorial.css?v={country_design_version}"><script type="application/ld+json">{json.dumps(schema,ensure_ascii=False)}</script></head><body data-country="{esc(iso)}"><a class="skip" href="#content">Ugrás a tartalomhoz</a><header class="topbar"><div class="wrap navrow"><a class="brand" href="../../"><span class="mark">HU</span><span>DORAPP</span></a>{country_navigation(name)}</div></header><main id="content"><section class="hero country-hero"><div class="wrap"><div class="eyebrow">DORAPP · {iso.upper()}</div><h1>{esc(name)} <span>magyar közösségei</span></h1><p class="lead">{counts.get("organizations",0)} {directory_label} · {counts.get("education",0)} {education_label} · {counts.get("events",0)} program a jelenlegi adatállapot szerint.</p><p class="hero-proof"><strong>Forrásalapú rendszer.</strong> Kutatási állapot: {research_label}.</p>{hero_links}</div></section>{body_sections}</main><footer><div class="wrap footer-grid"><div><b>DORAPP</b><p>Forrásalapú magyar diaszpóra-címtár és programnaptár.</p></div><div><a href="../../forrasok.html">Források és módszertan</a><br><a href="../../adatminoseg.html">Adatminőség</a></div><div><a href="/impresszum.html">Impresszum</a><br><a href="/impresszum.html#adatvedelem">Adatvédelem</a></div><div class="site-credit">A <a href="https://www.magyariskola.at/" target="_blank" rel="noopener external">Bécsi Magyar Iskola</a> – <a href="https://rolunk.at/aktualis/a-fiataloknak-ma-mar-bizonyitek-kell-egy-becsi-kreativ-kozosseg-uj-generaciot-epit/" target="_blank" rel="noopener external">Be Smart Kids Club</a> csapata hozta létre.<br><a href="mailto:dor@ukkv.at">dor@ukkv.at</a></div></div></footer><script src="../../country.js?v={country_js_version}" defer></script><script src="../../ui.js?v={COUNTRY_MENU_VERSION}-ukkv-contact" defer></script></body></html>'''
    (out/"index.html").write_text(doc,encoding="utf-8")

print(f"Generated {len(registry.get('countries',[]))} country routes")

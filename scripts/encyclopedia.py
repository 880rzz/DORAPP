"""Reviewed Wikipedia links for DORAPP. No live Wikipedia requests at runtime."""
import html
import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, unquote
from country_navigation import COUNTRY_MENU_VERSION

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data/encyclopedia.json"
SITE = "https://www.diaszporaterkep.hu"
STATUS = {"living": "Élő személy", "deceased": "Elhunyt személy"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")

def norm(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "")).casefold()
                   if not unicodedata.combining(c)).strip()

def esc(value):
    return html.escape(str(value or ""), quote=True)

def wiki_article(url):
    try:
        p = urlsplit(url)
        title = unquote(p.path[6:]) if p.path.startswith("/wiki/") else ""
        return (p.scheme == "https" and re.fullmatch(r"[a-z][a-z0-9-]*\.wikipedia\.org", p.netloc or "")
                and title and not re.search(r"[:/\x00-\x1f]", title) and not p.fragment and not p.query
                and not title.startswith(("Main_Page", "Kezdőlap")))
    except (TypeError, ValueError):
        return False

def load_registry():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))

def organization_key(country, record_id):
    return f"{country}/{record_id}"

def wiki_url(row):
    return next((url for url in row.get("wikipedia", []) if wiki_article(url)), "")

def valid_row(row):
    return bool(row and row.get("verifiedOn") and row.get("sources") and wiki_url(row))

def lookup_organization(registry, country, record_id):
    row = registry["organizations"].get(organization_key(country, record_id))
    return row if valid_row(row) else {}

def encyclopedia_badge(links):
    url = wiki_url({"wikipedia": links})
    return (f'<a class="wiki-badge" href="{esc(url)}" rel="noopener external" target="_blank">'
            '<img src="/assets/wikipedia-w.svg" width="18" height="18" alt=""> Wikipédia</a>') if url else ""

def person_link(registry, country, record_id, name):
    key = organization_key(country, record_id)
    for row in registry["people"]:
        if (valid_row(row) and key in row.get("organizationKeys", [])
                and norm(name) in {norm(n) for n in [row["name"], *row.get("aliases", [])]}):
            return encyclopedia_badge(row["wikipedia"])
    return ""

def validate_registry(registry):
    countries = {c["iso2"] for c in json.loads((ROOT / "data/global.json").read_text())["countries"]}
    seen = set()
    rows = list(registry["organizations"].items()) + [(p["id"], p) for p in registry["people"]]
    for key, row in rows:
        if key in seen or not valid_row(row) or not row.get("name"):
            raise ValueError(f"Invalid encyclopedia row: {key}")
        seen.add(key)
        date.fromisoformat(row["verifiedOn"])
        if not all(wiki_article(url) for url in row["wikipedia"]):
            raise ValueError(f"Not a direct Wikipedia article: {key}")
        for source in row["sources"]:
            src = urlsplit(source)
            if src.scheme != "https" or not src.hostname or src.username or src.hostname.endswith(".wikipedia.org"):
                raise ValueError(f"Independent source needed: {key}")
        if "/" in key:
            country, rid = key.split("/", 1)
            if country not in countries or not SLUG.fullmatch(rid):
                raise ValueError(f"Invalid organization key: {key}")
            source = ROOT / "data/countries" / country / ("education.json" if row.get("profileKind") == "education" else "organizations.json")
            payload = json.loads(source.read_text())
            records = payload.get("organizations") or payload.get("institutions") or payload.get("education") or payload.get("items") or []
            if not any(o.get("id") == rid and o.get("status") not in {"candidate","unverified","needs-review","needs_review"} for o in records):
                raise ValueError(f"Wikipedia row has no public profile: {key}")
        elif (not SLUG.fullmatch(key) or not set(row.get("countries", [])) or not set(row["countries"]) <= countries
              or row.get("status") not in STATUS or not row.get("connection")
              or not set(row.get("organizationKeys", [])) <= set(registry["organizations"])):
            raise ValueError(f"Invalid public person record: {key}")

def render_directory(registry):
    validate_registry(registry)
    country_data = json.loads((ROOT / "data/global.json").read_text())["countries"]
    labels = {c["iso2"]: (c.get("name", {}).get("hu") or c.get("name", {}).get("en") or c["iso2"]) for c in country_data}
    rows = []
    for key, row in registry["organizations"].items():
        country, rid = key.split("/")
        kind = "education" if row.get("profileKind") == "education" else "organizations"
        extra = f'<a href="/countries/{country}/{kind}/{rid}.html">DÖR-adatlap</a>'
        rows.append((key.replace("/", "-"), "organization", [country], row, extra))
    for row in registry["people"]:
        rows.append((row["id"], row["status"], row["countries"], row, ""))
    def render(record):
        key, kind, countries, row, extra = record
        category = STATUS.get(kind, "Szervezet")
        location = ", ".join(labels[c] for c in countries)
        search = " ".join([row["name"], *row.get("aliases", []), location, category, row.get("connection", ""), *[unquote(url.split("/wiki/",1)[1]).replace("_"," ") for url in row["wikipedia"]]])
        citations = " · ".join(f'<a href="{esc(src)}" rel="noopener external" target="_blank">Ellenőrző forrás {i}</a>' for i, src in enumerate(row["sources"], 1))
        return f'''<li id="{esc(key)}" data-kind="{esc(kind)}" data-countries="{esc(" ".join(countries))}" data-search="{esc(norm(search))}">
        <div><p class="wiki-meta">{esc(category)} · {esc(location)}</p><h2>{esc(row["name"])}</h2>
        {f'<p>{esc(row["connection"])}</p>' if row.get("connection") else ""}
        <p class="wiki-source">{citations}</p></div><div class="wiki-links">{encyclopedia_badge(row["wikipedia"])}{extra}</div></li>'''
    country_options = "".join(f'<option value="{code}">{esc(labels[code])}</option>' for code in sorted({c for _,_,countries,_,_ in rows for c in countries}, key=lambda v: norm(labels[v])))
    entries = "\n".join(render(row) for row in sorted(rows, key=lambda x: norm(x[3]["name"])))
    p = ROOT / "wikipedia/index.html"
    p.parent.mkdir(exist_ok=True)
    p.write_text(f'''<!doctype html>
<html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wikipédia-hivatkozások a magyar diaszpórához | DÖR</title><meta name="description" content="A magyar diaszpóra szervezeteinek és közéleti szereplőinek ellenőrzött Wikipédia-hivatkozásai.">
<meta property="og:title" content="Wikipédia-hivatkozások a magyar diaszpórához | DÖR">
<meta property="og:description" content="A magyar diaszpóra szervezeteinek és közéleti szereplőinek ellenőrzött Wikipédia-hivatkozásai.">
<meta property="og:url" content="https://www.diaszporaterkep.hu/wikipedia/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="DÖR – Diaszpóra Térkép">
<meta property="og:image" content="https://www.diaszporaterkep.hu/assets/dor-social-card-v3.jpg">
<meta property="og:image:alt" content="DÖR – Magyar diaszpóra-térkép">
<script type="application/ld+json">{{"@context": "https://schema.org", "@type": "CollectionPage", "@id": "https://www.diaszporaterkep.hu/wikipedia/#page", "url": "https://www.diaszporaterkep.hu/wikipedia/", "name": "Wikipédia-hivatkozások a magyar diaszpórához | DÖR", "description": "A magyar diaszpóra szervezeteinek és közéleti szereplőinek ellenőrzött Wikipédia-hivatkozásai.", "inLanguage": "hu", "isPartOf": {{"@id": "https://www.diaszporaterkep.hu/#website"}}}}</script>
<link rel="canonical" href="{SITE}/wikipedia/"><link rel="icon" href="/favicon.svg?v=dor-logo-clean-20261217" type="image/svg+xml">
<link rel="stylesheet" href="/styles.css"><link rel="stylesheet" href="/design-editorial.css?v={COUNTRY_MENU_VERSION}"><script src="/wikipedia/search.js" defer></script></head>
<body><a class="skip-link" href="#main">Ugrás a tartalomra</a>
<header class="topbar"><div class="wrap navrow"><a class="brand" href="/"><span class="mark">HU</span><span>DORAPP</span></a>
<nav aria-label="Fő navigáció"><a href="/">Térkép</a><a href="/#szervezetek">Szervezetek</a><a href="/forrasok.html">Források</a></nav></div></header>
<main id="main"><section class="hero"><div class="wrap"><div class="eyebrow">Magyar diaszpóra</div>
<h1>Wikipédia-kereső</h1><p class="lead">Ellenőrzött Wikipédia-szócikkek magyar diaszpóraszervezetekről, valamint a diaszpórához nyilvánosan és dokumentáltan kötődő élő és elhunyt személyekről.</p>
<p>A lista bővül. Egy név hiánya nem jelenti azt, hogy nincs róla szócikk. A Wikipédia külső forrás; a jelölés nem jelent Wikipédia-támogatást vagy partnerséget.</p></div></section>
<section class="section wiki-directory"><div class="wrap">
<div class="wiki-filters" role="search" aria-label="Wikipédia-találatok szűrése" hidden>
<label>Név vagy kulcsszó<input id="wikiQuery" type="search" autocomplete="off" placeholder="Név, ország, nyilvános szerep…"></label>
<label>Típus<select id="wikiKind"><option value="">Minden típus</option><option value="organization">Szervezetek</option><option value="living">Élő személyek</option><option value="deceased">Elhunyt személyek</option></select></label>
<label>Ország<select id="wikiCountry"><option value="">Minden ország</option>{country_options}</select></label>
</div><p id="wikiCount" class="result-count" role="status">{len(rows)} ellenőrzött hivatkozás</p><p id="wikiEmpty" hidden>Nincs találat ezekkel a szűrőkkel.</p>
<ul class="wiki-results" aria-label="Ellenőrzött Wikipédia-hivatkozások">{entries}</ul>
</div></section></main>
<footer><div class="wrap footer-grid footer-compact"><strong class="footer-name">DÖR – Diaszpóra Ökoszisztéma Rendszer</strong><nav class="footer-nav" aria-label="Lábléc"><a href="/forrasok.html">Forráskezelés</a><a href="/impresszum.html">Impresszum</a><a href="/impresszum.html#adatvedelem">Adatvédelem</a></nav></div></footer></body></html>''', encoding="utf-8")

def public_related_people(registry, country, record_id, existing):
    key = organization_key(country, record_id)
    names = {norm(row.get("name")) for row in existing if isinstance(row, dict)}
    return [row for row in registry["people"] if valid_row(row)
            and key in row.get("organizationKeys", [])
            and not names.intersection(norm(v) for v in [row["name"], *row.get("aliases", [])])]

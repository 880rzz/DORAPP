#!/usr/bin/env python3
"""Generate the compact global autocomplete index from reviewed country datasets."""
import json
import unicodedata
from pathlib import Path
from urllib.parse import quote
from event_time import upcoming
from search_public_fields import (
    category_fields, event_category_fields, public_event_address, public_location,
    public_organization_fields, read_taxonomy, strings,
)

from validate_civic_records import has_civic_documentation

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
READY = {"reviewed", "verified-zero"}
UNPUBLISHED = {"candidate", "unverified", "needs-review", "needs_review"}

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def country_label(country):
    names = country.get("name") or {}
    return names.get("hu") or names.get("en") or str(country.get("iso2", "")).upper()

def norm(value):
    s = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).casefold().strip()

def compact_summary(entity):
    text = str(entity.get("intro") or entity.get("summary") or "").strip()
    return text if len(text) <= 220 else text[:217].rstrip() + "..."

def organization_category(entity, education=False):
    if education:
        return "Oktatás"
    haystack = norm(" ".join(str(x) for x in [entity.get("type"), entity.get("name"), *(entity.get("activities") or [])] if x))
    groups = (
        ("Egyházi közösség", ("church", "parish", "congregation", "reformed", "catholic", "baptist", "egyhaz", "templom")),
        ("Cserkészet", ("scout", "cserkesz")),
        ("Média", ("media", "radio", "newspaper", "magazine", "directory", "sajto", "ujsag")),
        ("Hagyományőrzés", ("folk", "folklore", "dance", "neptanc", "hagyomany")),
        ("Oktatás", ("school", "education", "academy", "language", "iskola", "oktatas", "ovoda")),
        ("Kultúra", ("cultural", "culture", "choir", "theatre", "music", "kultura", "korus", "szinhaz", "muvesz")),
        ("Szakmai és gazdasági", ("business", "chamber", "professional", "scientific", "gazdasagi", "szakmai", "tudomany")),
    )
    for label, keywords in groups:
        if any(keyword in haystack for keyword in keywords):
            return label
    return "Közösségi szervezet"

def entity_items(payload, keys):
    for key in keys:
        if isinstance(payload.get(key), list):
            return payload[key]
    return []

registry = read_json(DATA / "global.json", {"countries": []})
country_aliases = {
    row["iso2"]: [row.get("iso3"), *(row.get("name") or {}).values()]
    for row in registry.get("countries", []) if row.get("iso2")
}

organization_taxonomy = read_taxonomy(DATA / "organizations.json", "categoryDefinitions")
program_taxonomy = read_taxonomy(DATA / "events.json", "programCategoryDefinitions")
items = []
seen = set()

def add(item):
    key = (item.get("type"), item.get("subtype") or "", item.get("country"), item.get("id") or norm(item.get("label")))
    if key in seen:
        return
    seen.add(key)
    terms = [*item.get("searchParts", []), *country_aliases.get(item.get("country"), [])]
    item["search"] = norm(" ".join(dict.fromkeys(str(term) for term in terms if term)))
    item.pop("searchParts", None)
    items.append(item)

for country in registry.get("countries", []):
    iso = country.get("iso2")
    if not iso:
        continue
    label = country_label(country)
    status = country.get("researchStatus", "unresearched")
    route = country.get("route") or f"countries/{iso}/"
    add({
        "type": "country",
        "id": iso,
        "label": label,
        "country": iso,
        "countryLabel": label,
        "href": route,
        "ready": status in READY,
        "researchStatus": status,
        "searchParts": [label, iso, country.get("iso3"), *(country.get("name") or {}).values()],
    })
    # A fully verified organization remains discoverable while its country
    # is still being researched; country completion is a separate assertion.
    published_country = status in READY
    if not published_country and not (DATA / "countries" / iso / "organizations.json").exists():
        continue

    base = DATA / "countries" / iso
    org_data = read_json(base / "organizations.json", {})
    edu_data = read_json(base / "education.json", {})
    event_data = read_json(base / "events.json", {})
    orgs = entity_items(org_data, ("organizations", "items"))
    edus = entity_items(edu_data, ("institutions", "education", "items"))
    events = entity_items(event_data, ("events", "items"))

    cities = {}
    activities = {}

    for org in orgs:
        if org.get("status") in UNPUBLISHED:
            continue
        if not published_country and not has_civic_documentation(org) and not (
            org.get("profileVerifiedAt") and any(
                isinstance(e,dict) and e.get("url") and e.get("type") in {"official","government","institutional","registry"}
                for e in (org.get("evidenceSources") or [])
            )
        ):
            continue
        if org.get("entityClass") == "activity":
            continue
        oid = org.get("id")
        name = org.get("name")
        if not oid or not name:
            continue
        city = org.get("city") or ""
        place = public_organization_fields(org)
        classifications = category_fields(org.get("categories"), organization_taxonomy)
        aliases = strings(org.get("aliases")) + strings(org.get("alternateNames"))
        if city:
            cities[norm(city)] = city
        add({
            "type": "organization",
            "id": oid,
            "label": name,
            "country": iso,
            "countryLabel": label,
            "city": city,
            "entityType": org.get("type") or "Szervezet",
            "category": organization_category(org),
            **classifications,
            **place,
            "summary": compact_summary(org),
            "meta": " · ".join(v for v in [city, org.get("type")] if v),
            "href": f"countries/{iso}/organizations/{quote(str(oid))}.html",
            "searchParts": [name, city, org.get("region"), org.get("type"), org.get("intro"), org.get("summary"),
                            *(org.get("activities") or []), *aliases, *classifications.get("categories", []),
                            *place.get("addresses", []), *place.get("serviceCities", [])],
        })
        for activity in org.get("activities") or []:
            if activity:
                activities[norm(activity)] = str(activity)

    if not published_country:
        edus = []
        events = []

    for edu in edus:
        if edu.get("status") in UNPUBLISHED:
            continue
        eid = edu.get("id")
        name = edu.get("name")
        if not eid or not name:
            continue
        city = edu.get("city") or ""
        place = public_organization_fields(edu)
        add({
            "type": "organization",
            "subtype": "education",
            "id": eid,
            "label": name,
            "country": iso,
            "countryLabel": label,
            "city": city,
            "entityType": edu.get("type") or "Oktatás",
            "category": organization_category(edu, education=True),
            **place,
            "summary": compact_summary(edu),
            "meta": " · ".join(v for v in [city, edu.get("type")] if v),
            "href": f"countries/{iso}/education/{quote(str(eid))}.html",
            "searchParts": [name, city, edu.get("region"), edu.get("type"), edu.get("intro"), edu.get("summary"),
                            *strings(edu.get("aliases")), *strings(edu.get("alternateNames")),
                            *place.get("addresses", []), *place.get("serviceCities", [])],
        })
        if city:
            cities[norm(city)] = city

    for event in events:
        start = event.get("startDate") or event.get("date")
        if not upcoming(start, event.get("endDate")):
            continue
        eid = event.get("id")
        name = event.get("name") or event.get("title")
        city = event.get("city") or ""
        if city:
            cities[norm(city)] = city
        classifications = event_category_fields(event, program_taxonomy)
        venue = public_location(event.get("venue"))
        address = public_event_address(event)
        for activity in event.get("categories") or []:
            if activity:
                activities[norm(activity)] = str(activity)
        if eid and name:
            add({
                "type": "program",
                "startDate": start,
                "endDate": event.get("endDate"),
                "id": eid,
                "label": name,
                "country": iso,
                "countryLabel": label,
                "city": city,
                **classifications,
                **({"address": address} if address else {}),
                "meta": " · ".join(v for v in [start, city, venue] if v),
                "href": f"countries/{iso}/events/{quote(str(eid))}.html",
                "searchParts": [name, city, event.get("region"), venue, address, event.get("organizer"),
                                event.get("description"), *classifications.get("categories", [])],
            })

    for city in sorted(cities.values(), key=norm):
        add({
            "type": "city",
            "id": norm(city),
            "label": city,
            "country": iso,
            "countryLabel": label,
            "meta": label,
            "href": f"countries/{iso}/?city={quote(city)}",
            "searchParts": [city, label, iso],
        })

    for activity in sorted(activities.values(), key=norm):
        add({
            "type": "activity",
            "id": norm(activity),
            "label": activity,
            "country": iso,
            "countryLabel": label,
            "meta": label,
            "href": f"countries/{iso}/?q={quote(activity)}",
            "searchParts": [activity, label, iso],
        })

items.sort(key=lambda x: (norm(x.get("label")), x.get("type", ""), x.get("country", "")))
out = {
    "schemaVersion": 1,
    "readyStatuses": sorted(READY),
    "generatedFrom": "data/global.json + reviewed country datasets",
    "count": len(items),
    "items": items,
}
(DATA / "global-search-index.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Global search index: {len(items)} items")

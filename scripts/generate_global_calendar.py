#!/usr/bin/env python3
"""Generate a global future-event calendar from reviewed country datasets."""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from event_time import upcoming, instant
from search_public_fields import (
    event_category_fields, public_event_address, public_location, read_taxonomy,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
READY = {"reviewed", "verified-zero"}

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def country_label(country):
    names = country.get("name") or {}
    return names.get("hu") or names.get("en") or str(country.get("iso2", "")).upper()

registry = read_json(DATA / "global.json", {"countries": []})
program_taxonomy = read_taxonomy(DATA / "events.json", "programCategoryDefinitions")
now = datetime.now(timezone.utc)
events = []

for country in registry.get("countries", []):
    iso = country.get("iso2")
    if not iso or country.get("researchStatus") not in READY:
        continue
    label = country_label(country)
    payload = read_json(DATA / "countries" / iso / "events.json", {})
    for event in payload.get("events", payload.get("items", [])):
        start_raw = event.get("startDate") or event.get("date")
        if not instant(start_raw) or not upcoming(start_raw, event.get("endDate"), now=now):
            continue
        eid = event.get("id")
        name = event.get("name") or event.get("title")
        if not eid or not name:
            continue
        classifications = event_category_fields(event, program_taxonomy)
        address = public_event_address(event)
        events.append({
            "id": eid,
            "country": iso,
            "countryLabel": label,
            "name": name,
            "startDate": start_raw,
            "endDate": event.get("endDate"),
            "city": event.get("city"),
            "region": event.get("region"),
            "venue": public_location(event.get("venue")) or None,
            **({"address": address} if address else {}),
            "organizer": event.get("organizer"),
            "organizerId": event.get("organizerId") or event.get("organizationId"),
            "categories": [],
            **classifications,
            "sourceUrl": event.get("sourceUrl"),
            "href": f"countries/{iso}/events/{quote(str(eid))}.html",
        })

events.sort(key=lambda e: (instant(e["startDate"]), str(e.get("countryLabel") or ""), str(e.get("name") or "")))
out = {
    "schemaVersion": 1,
    "generatedAt": now.isoformat(),
    "readyStatuses": sorted(READY),
    "count": len(events),
    "events": events,
}
path = DATA / "global-events.json"
previous = read_json(path, {})
# Generated time denotes a changed published feed, not a check attempt. Rebuilds
# with identical events must not manufacture a commit and interrupt Pages.
def payload(data):
    return {k:v for k,v in data.items() if k != "generatedAt"}
if payload(previous) == payload(out) and previous.get("generatedAt"):
    out["generatedAt"] = previous["generatedAt"]
rendered = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
if not path.exists() or path.read_text(encoding="utf-8") != rendered:
    path.write_text(rendered, encoding="utf-8")
print(f"Global future events: {len(events)}")

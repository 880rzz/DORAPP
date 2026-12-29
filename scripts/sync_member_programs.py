#!/usr/bin/env python3
"""Mirror federation member programs from the Ökoszisztéma authority.

Only explicitly verified, dated events enter the DORAPP event calendar.
Undated social announcements remain in the separate source-discovery registry.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from event_time import archived
from event_aliases import normalize_event_alias
from update_events import apply_editorial_event_details, partition_events
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "member-programs-ecosystem.json"
EVENTS = DATA / "events.json"
ORGS = DATA / "organizations.json"
SOURCE = "https://raw.githubusercontent.com/880rzz/okoszisztema/main/data/member-programs.json"
MARKER = "ecosystem-member-programs"


def https_url(value):
    u = urlparse(str(value or ""))
    return u.scheme == "https" and bool(u.netloc)


def valid_date(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        return bool(datetime.fromisoformat(value.replace("Z", "+00:00")))
    except (ValueError, TypeError):
        return False


def validate_registry(payload):
    if not isinstance(payload, dict) or payload.get("schemaVersion") != 1:
        raise ValueError("Unsupported member program schema")
    if payload.get("sourceRepository") != "880rzz/okoszisztema":
        raise ValueError("Member program source ownership mismatch")
    if not isinstance(payload.get("programCandidates"), list) or not isinstance(payload.get("verifiedEvents"), list):
        raise ValueError("Missing candidate / verified event arrays")
    seen = set()
    for entry in payload["programCandidates"]:
        if not isinstance(entry, dict) or not entry.get("id") or entry["id"] in seen:
            raise ValueError("Missing or duplicate candidate ID")
        seen.add(entry["id"])
        if entry.get("status") != "date-unverified" or not entry.get("memberId") or not entry.get("organizerId") or not entry.get("title"):
            raise ValueError("Invalid unverified candidate")
        if entry.get("startDate") or entry.get("endDate") or not https_url(entry.get("sourceUrl")):
            raise ValueError("Candidate cannot assert a date or use a non-HTTPS source")
    for entry in payload["verifiedEvents"]:
        if not isinstance(entry, dict) or entry.get("verificationStatus") != "verified":
            raise ValueError("Only verified member events may be imported")
        for required in ("id", "memberId", "organizerId", "name", "startDate", "sourceUrl", "verifiedAt"):
            if not entry.get(required):
                raise ValueError("Verified event missing " + required)
        if entry["id"] in seen:
            raise ValueError("Duplicate program ID")
        seen.add(entry["id"])
        if not valid_date(entry["startDate"]) or (entry.get("endDate") and not valid_date(entry["endDate"])):
            raise ValueError("Malformed verified event date")
        if not https_url(entry["sourceUrl"]) or not valid_date(entry["verifiedAt"]):
            raise ValueError("Verified event missing valid evidence")
    return payload


# The authority's v1 feed has venue/address, but no structured venue city.
# The same organizer and source cover both Linz and Wels. Match the exact
# published Wels address rather than inferring a city from the organizer.
WELS_HUNGARIAN_SERVICE_SOURCE = (
    "https://www.dioezese-linz.at/institution/8038/ueberuns/"
    "gottesdiensteveranstaltun/article/21612.html"
)


def verified_event_city(entry, org):
    if (
        entry.get("organizerId") == "katolikus-linz"
        and entry.get("sourceUrl") == WELS_HUNGARIAN_SERVICE_SOURCE
        and entry.get("address") == "Königsederstraße 20, 4600 Wels, Ausztria"
    ):
        return "Wels"
    return org["city"]


WELS_SCOUT_TIME_CONFLICT_ID = "cserkesz-80-cserkésztalálkozó-2027-01-09t00-00-02-00"
WELS_SCOUT_TIME_CONFLICT_SOURCE = (
    "https://wels.cserkesz.eu/events/cserkesztalalkozo-2-2-9-2-9-4-2-2-3/"
)


def verified_event_timing(entry):
    start, end = entry["startDate"], entry.get("endDate") or ""
    description = entry.get("description") or ""
    # Organizer's event widget gives midnight to midnight, while its agenda
    # gives an afternoon window. Publish the date, not either disputed time.
    # This applies only to the documented source, event, and placeholder pair.
    if (
        entry.get("id") == WELS_SCOUT_TIME_CONFLICT_ID
        and entry.get("sourceUrl") == WELS_SCOUT_TIME_CONFLICT_SOURCE
        and start.startswith("2027-01-09T00:00")
        and end.startswith("2027-01-09T00:00")
    ):
        note = "A program dátuma január 9. A kezdési és befejezési idő még nincs megerősítve. "
        agenda = "A szervező oldalán szereplő tájékoztató napirend: " + description if description else ""
        return "2027-01-09", "", (note + agenda).strip()
    return start, end, description


def event_records(payload, organizations):
    output = []
    for entry in payload["verifiedEvents"]:
        org = organizations.get(entry["organizerId"])
        if not org or not any(x.get("umbrellaId") == "kozponti-szovetseg" for x in org.get("memberships", [])):
            raise ValueError("Verified event organizer is not a federation member: " + entry["organizerId"])
        if entry.get("eventStatus") == "https://schema.org/EventCancelled":
            continue
        start, end, description = verified_event_timing(entry)
        output.append({
            "id": entry["id"],
            "organizationId": entry["organizerId"],
            "name": entry["name"],
            "organizer": org["name"],
            "state": org["state"],
            "city": verified_event_city(entry, org),
            "venue": entry.get("venue") or "",
            "address": entry.get("address") or "",
            "startDate": start,
            "endDate": end,
            "description": description,
            "sourceUrl": entry["sourceUrl"],
            "verifiedAt": entry["verifiedAt"],
            "eventStatus": entry.get("eventStatus") or "https://schema.org/EventScheduled",
            "attendanceMode": entry.get("attendanceMode") or "https://schema.org/OfflineEventAttendanceMode",
            "registrationUrl": entry.get("registrationUrl"),
            "price": entry.get("price"),
            "priceCurrency": entry.get("priceCurrency"),
            "performers": entry.get("performers") or [],
            "audience": entry.get("audience"),
            "image": entry.get("image"),
            "programCategories": entry.get("programCategories") or ["kozosseg"],
            "sourceType": MARKER,
            "authoritySource": payload["authority"],
        })
    return output


def load_registry(offline=False):
    if offline:
        return validate_registry(json.loads(CACHE.read_text(encoding="utf-8")))
    try:
        req = Request(SOURCE, headers={"User-Agent": "DORAPP-federation-source-sync/1.0", "Accept": "application/json"})
        with urlopen(req, timeout=12) as response:
            payload = json.load(response)
        return validate_registry(payload)
    except Exception as exc:
        if not CACHE.exists():
            raise
        print("WARN: federation source unavailable; using last validated local mirror:", str(exc), file=sys.stderr)
        return validate_registry(json.loads(CACHE.read_text(encoding="utf-8")))


def sync(payload):
    source_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if not CACHE.exists() or CACHE.read_text(encoding="utf-8") != source_text:
        CACHE.write_text(source_text, encoding="utf-8")
    orgs = {x["id"]: x for x in json.loads(ORGS.read_text(encoding="utf-8"))["organizations"]}
    imported = event_records(payload, orgs)
    doc = json.loads(EVENTS.read_text(encoding="utf-8"))
    previous = doc["events"]
    normalized_imports = {}
    for e in imported:
        item=normalize_event_alias(e, "at")
        # Prefer an exact canonical record over a repeated legacy-spelling record.
        if item["id"] not in normalized_imports or item["id"] == e["id"]:
            normalized_imports[item["id"]]=item
    imported=apply_editorial_event_details(list(normalized_imports.values()))
    previous_current = [e for e in previous if normalize_event_alias(e,"at")["id"] == e["id"]]
    canonical_by_id = {e["id"]: e for e in imported}
    canonical_ids = set(canonical_by_id)
    for e in previous_current:
        if e["id"] in canonical_ids and e.get("sourceType") != MARKER:
            authoritative = canonical_by_id[e["id"]]
            # Existing DORAPP-verified association events may migrate once,
            # but never silently overwrite an unrelated event with the same ID.
            if any(str(e.get(k) or "") != str(authoritative.get(k) or "")
                   for k in ("organizationId", "name", "startDate", "sourceUrl")):
                raise ValueError("Program ID collision with independent DORAPP event: " + e["id"])
    new_events = [e for e in previous_current if (e.get("sourceType") != MARKER or archived(e.get("startDate"), e.get("endDate"))) and e["id"] not in canonical_ids] + imported
    current, archive = partition_events(new_events, doc.get("archive", []))
    if current != previous or archive != doc.get("archive", []):
        doc["events"] = current
        doc["archive"] = archive
        doc["updated"] = datetime.now().astimezone().isoformat()
        EVENTS.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Federation source synced: %d pending leads; %d verified events" %
          (len(payload["programCandidates"]), len(imported)))


if __name__ == "__main__":
    sync(load_registry("--offline" in sys.argv))

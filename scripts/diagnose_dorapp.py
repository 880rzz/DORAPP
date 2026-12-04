#!/usr/bin/env python3
"""Read-only inventory and evidence-health checks; not verification of public claims."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import quote, urldefrag, urlsplit
from xml.etree.ElementTree import ParseError

from event_time import instant

import audit_profile_surfaces
import audit_site_links

ROOT = Path(__file__).resolve().parents[1]
from validate_field_evidence import CLAIMS, MAX_EVIDENCE_AGE_DAYS, is_public_url

COUNTRY = re.compile(r"[a-z]{2}\Z")
RECORD_ID = re.compile(r"[\w-]+\Z")
MONTH = re.compile(r"/(\d{4})-(0[1-9]|1[0-2])/?$")
EXCLUDED = {"candidate", "unverified", "needs-review", "needs_review"}
AUTHORITATIVE_TYPES = {"official", "first-party", "government", "registry", "institutional", "municipal", "church-official"}
GOOD = {"ok", "ok-events", "ok-no-structured-event", "ok-non-html"}
DATASETS = {
    "organizations": ("organizations.json", ("organizations", "items"), "szervezetek"),
    "education": ("education.json", ("institutions", "education", "items"), "oktatas"),
    "events": ("events.json", ("events", "items"), "esemenyek"),
}
FIELDS = {
    "organizations": {
        "name": ("name",), "type": ("type",), "country": ("country",), "city": ("city",),
        "region": ("region", "state"), "description": ("intro", "summary"), "website": ("website",),
        "email": ("email",), "phone": ("phone",), "address": ("address",),
        "programSource": ("calendarSources", "eventSources"),
    },
    "education": {
        "name": ("name",), "type": ("type",), "country": ("country",), "city": ("city",),
        "region": ("region", "state"), "description": ("summary", "intro"), "website": ("website",),
        "email": ("email",), "phone": ("phone",), "address": ("address",), "venue": ("venue",),
    },
    "events": {
        "name": ("name", "title"), "country": ("country",), "startDate": ("startDate", "date"),
        "venue": ("venue",), "city": ("city",), "organizer": ("organizer", "organizerId", "organizationId"),
        "sourceUrl": ("sourceUrl",), "registrationUrl": ("registrationUrl",),
    },
}


def public_url(value):
    """Syntactic public web URL check, not a network or ownership assertion."""
    if not isinstance(value, str) or not value.strip() or any(ch.isspace() for ch in value.strip()):
        return None
    try:
        if not is_public_url(value.strip()):
            return None
        return urldefrag(value.strip())[0]
    except ValueError:
        return None


def day(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value) if len(value) == 10 else datetime.fromisoformat(value).date()
    except ValueError:
        return None


def rows_for(doc, keys):
    for key in keys:
        if key in doc:
            return doc[key] if isinstance(doc[key], list) else None
    return None


def items(value):
    return value if isinstance(value, list) else []


def populated(value):
    return bool(value.strip()) if isinstance(value, str) else bool(value)


def evidence(record):
    cited = set()
    authoritative = set()
    for source in items(record.get("evidenceSources")):
        if isinstance(source, dict) and (url := public_url(source.get("url"))):
            cited.add(url)
            if source.get("type") in AUTHORITATIVE_TYPES:
                authoritative.add(url)
    if url := public_url(record.get("sourceUrl")):
        cited.add(url)
    return cited, authoritative


def field_evidence_status(record, key, as_of):
    """Recognize documented field evidence without claiming to have rechecked it."""
    mapping = record.get("fieldEvidence")
    if mapping is None or isinstance(mapping, dict) and key not in mapping:
        return "present-without-field-evidence"
    if not isinstance(mapping, dict):
        return "invalid-field-evidence"
    raw = mapping[key]
    entries = raw if isinstance(raw, list) else [raw]
    dates = [day(entry.get("checkedAt")) for entry in entries if isinstance(entry, dict)]
    if not entries or len(entries) != len(dates) or not all(
        public_url(entry.get("url")) and checked is not None and checked <= as_of
        for entry, checked in zip(entries, dates)
    ):
        return "invalid-field-evidence"
    if (as_of - min(dates)).days > MAX_EVIDENCE_AGE_DAYS:
        return "field-evidence-stale"
    return "field-evidence-recorded"

def count(value):
    return value if type(value) is int and value >= 0 else 0


def diagnose(root, as_of):
    root = Path(root).resolve()
    issues = []

    def issue(severity, code, country=None, dataset=None, record_id=None, path=None, field=None):
        values = {"severity": severity, "code": code, "country": country, "dataset": dataset,
                  "recordId": record_id, "path": path, "field": field}
        issues.append({k: v for k, v in values.items() if v is not None})

    def read(rel, required=False, severity="blocker"):
        path = root / rel
        if not path.is_file():
            if required:
                issue(severity, "missing-json", path=rel)
            return {}
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(obj, dict):
                raise ValueError("not-an-object")
            return obj
        except (OSError, UnicodeError, ValueError):
            issue(severity, "invalid-json", path=rel)
            return {}

    registry = read("data/global.json", required=True)
    manifest = read("data/countries/datasets.json", required=True)
    search = read("data/global-search-index.json", required=True)
    calendar = read("data/global-events.json", required=True)
    link_snapshot = read("data/link-audit.json", severity="review")
    calendar_snapshot = read("data/countries/event-source-coverage.json", severity="review")
    external_statuses = {}
    external_counts = Counter()
    for row in items(link_snapshot.get("externalResults")):
        if not isinstance(row, dict) or not (url := public_url(row.get("url"))):
            continue
        status = row.get("status")
        if isinstance(status, str):
            external_statuses[url] = status
            external_counts[status] += 1

    countries = {}
    country_counts = Counter()
    stats = defaultdict(Counter)
    field_counts = defaultdict(lambda: defaultdict(Counter))
    case_keys = set()
    record_audit = []
    event_keys = {}
    country_ids = set()

    def validate_route(path, iso, kind=None, item_id=None):
        if not (root / path).is_file():
            issue("blocker", "missing-page", iso, kind, item_id, path)

    def visit(iso, kind, record, record_path, event_archive=False):
        if not isinstance(record, dict):
            issue("blocker", "invalid-record", iso, kind, path=record_path)
            return
        rec_id = record.get("id")
        if not isinstance(rec_id, str) or not RECORD_ID.fullmatch(rec_id):
            issue("blocker", "invalid-record-id", iso, kind, path=record_path)
            return
        key = (iso, kind, rec_id)
        if key in case_keys:
            issue("blocker", "duplicate-record-id", iso, kind, rec_id, record_path)
            return
        case_keys.add(key)
        stats[kind]["records"] += 1
        if kind == "organizations":
            stats[kind]["activities" if record.get("entityClass") == "activity" else "actualOrganizations"] += 1
        if kind == "events":
            stats[kind]["archived" if event_archive else "activeRecords"] += 1
            event_keys[iso, rec_id] = (record, event_archive)
            if not instant(record.get("startDate") or record.get("date")):
                issue("blocker", "invalid-event-start", iso, kind, rec_id, record_path, "startDate")
        found_country = record.get("country")
        if populated(found_country) and (not isinstance(found_country, str) or found_country.lower() != iso):
            issue("blocker", "country-conflicts-with-dataset", iso, kind, rec_id, record_path, "country")
        if not any(populated(record.get(key)) for key in FIELDS[kind]["name"]):
            issue("blocker", "missing-record-name", iso, kind, rec_id, record_path, "name")
        own_activity = record.get("entityClass") == "activity"
        excluded = isinstance(record.get("status"), str) and record["status"] in EXCLUDED
        if not (kind == "organizations" and (own_activity or excluded)):
            validate_route(f"countries/{iso}/{kind}/{rec_id}.html", iso, kind, rec_id)
        if iso == "at":
            legacy = DATASETS[kind][2]
            validate_route(f"{legacy}/{rec_id}.html", iso, kind, rec_id)

        cited, authoritative = evidence(record)
        recorded_date = day(record.get("profileVerifiedAt") or record.get("verifiedAt"))
        strength = ("recognized-profile-source-recorded" if authoritative and recorded_date and recorded_date <= as_of else
                    "source-registered-without-verified-scope" if cited else "no-cited-evidence")
        stats[kind][strength] += 1
        if not cited:
            issue("review", "missing-cited-evidence", iso, kind, rec_id, record_path)
        elif not recorded_date:
            issue("review", "missing-check-date", iso, kind, rec_id, record_path)
        elif recorded_date > as_of:
            issue("review", "check-date-in-future", iso, kind, rec_id, record_path)
        outcomes = [external_statuses.get(url) for url in cited]
        if outcomes and all(result in {"not-found"} for result in outcomes):
            stats[kind]["all-citations-reported-not-found"] += 1
            issue("review", "all-citations-reported-not-found", iso, kind, rec_id, record_path)
        elif any(result is not None and result not in GOOD for result in outcomes):
            stats[kind]["some-citations-unavailable-or-inconclusive"] += 1
            issue("review", "citation-availability-needs-review", iso, kind, rec_id, record_path)

        gaps, documented = 0, 0
        record_fields = {}
        aliases_by_field = dict(FIELDS[kind])
        covered = {alias for aliases in aliases_by_field.values() for alias in aliases}
        aliases_by_field.update({field: (field,) for field in sorted((CLAIMS & record.keys()) - covered - {"contact"})})
        contact = record.get("contact") if isinstance(record.get("contact"), dict) else {}
        for field, aliases in aliases_by_field.items():
            counts = field_counts[kind][field]
            actual = next((alias for alias in aliases if populated(record.get(alias))), None)
            if actual is None and field in {"email", "phone", "address"} and populated(contact.get(field)):
                actual = field
            if field == "country" and not populated(found_country):
                state = "dataset-context-only"
            elif actual is None:
                state = "missing"
            else:
                state = field_evidence_status(record, actual, as_of)
                if state == "field-evidence-recorded":
                    documented += 1
                else:
                    gaps += 1
                    if state != "present-without-field-evidence":
                        issue("review", state, iso, kind, rec_id, record_path, field)
            counts[state] += 1
            record_fields[field] = state
        stats[kind]["recordsWithAnyFieldEvidence"] += bool(documented)
        stats[kind]["recordsWithAnyPresentUnverifiedField"] += bool(gaps)
        if documented and not gaps:
            stats[kind]["recordsWithEvidenceForEveryPresentClaim"] += 1
        record_audit.append({
            "country": iso, "dataset": kind, "recordId": rec_id,
            "profileEvidence": strength, "fields": record_fields,
        })
        if kind in {"organizations", "education"}:
            for src in items(record.get("calendarSources")):
                if isinstance(src, dict) and src.get("ingestEvents") is True and (url := public_url(src.get("url"))):
                    match = MONTH.search(urlsplit(url).path)
                    if match and (int(match[1]), int(match[2])) < (as_of.year, as_of.month):
                        stats[kind]["past-month-calendar-configurations"] += 1
                        issue("review", "past-month-automatic-calendar", iso, kind, rec_id, record_path, "programSource")

    for entry in items(registry.get("countries")):
        if not isinstance(entry, dict) or not isinstance(iso := entry.get("iso2"), str) or not COUNTRY.fullmatch(iso):
            issue("blocker", "invalid-country-record", path="data/global.json")
            continue
        if iso in country_ids:
            issue("blocker", "duplicate-country-code", iso, path="data/global.json")
            continue
        country_ids.add(iso)
        status = entry.get("researchStatus") if isinstance(entry.get("researchStatus"), str) else "unknown"
        country_counts[status] += 1
        validate_route(f"countries/{iso}/index.html", iso)
        if entry.get("route") != f"countries/{iso}/" or entry.get("countryDataPath") != f"data/countries/{iso}/":
            issue("blocker", "registry-path-conflict", iso, path="data/global.json")
        measured = {}
        expected_manifest = set()
        for kind, (filename, keys, _) in DATASETS.items():
            mirror = f"data/countries/{iso}/{filename}"
            files_present = (root / mirror).is_file()
            if files_present:
                expected_manifest.add(filename)
            rel = f"data/{filename}" if iso == "at" else mirror
            doc = read(rel, required=iso == "at")
            if iso == "at" and read(mirror, required=True) != doc:
                issue("blocker", "austria-mirror-mismatch", iso, kind, path=mirror)
            parsed = rows_for(doc, keys)
            if parsed is None and (root / rel).is_file():
                issue("blocker", "invalid-record-array", iso, kind, path=rel)
            rows = parsed or []
            archived = items(doc.get("archive")) if kind == "events" else []
            if kind == "events" and "archive" in doc and not isinstance(doc["archive"], list):
                issue("blocker", "invalid-archive-array", iso, kind, path=rel)
            measured[kind] = len(rows)
            if kind == "organizations":
                measured["entities"] = len(rows)
                measured["activities"] = sum(isinstance(x, dict) and x.get("entityClass") == "activity" for x in rows)
                measured["organizations"] -= measured["activities"]
            if kind == "events":
                measured["archivedEvents"] = len(archived)
            for record in rows:
                visit(iso, kind, record, rel)
            for record in archived:
                visit(iso, kind, record, rel, event_archive=True)

        declared = entry.get("counts") if isinstance(entry.get("counts"), dict) else {}
        for field in ("entities", "organizations", "activities", "education", "events"):
            if type(declared.get(field)) is not int or declared[field] != measured.get(field, 0):
                issue("blocker", "registry-count-mismatch", iso, path="data/global.json", field=field)
        bundle = manifest.get(iso)
        if not isinstance(bundle, list) or not all(isinstance(x, str) for x in bundle) or sorted(bundle) != sorted(expected_manifest):
            issue("blocker", "dataset-manifest-mismatch", iso, path="data/countries/datasets.json")
        if not measured.get("organizations") and status != "verified-zero":
            issue("review", "no-canonical-organization-records", iso)
        countries[iso] = {"researchStatus": status, **measured}

    if not country_ids or registry.get("countryUniverseSize") != len(country_ids):
        issue("blocker", "country-universe-mismatch", path="data/global.json")
    if set(manifest) - country_ids:
        issue("blocker", "manifest-unknown-country", path="data/countries/datasets.json")
    for folder in sorted((root / "data/countries").glob("*")):
        if folder.is_dir() and folder.name not in country_ids and any((folder / v[0]).is_file() for v in DATASETS.values()):
            issue("blocker", "unregistered-country-dataset", path=f"data/countries/{folder.name}")
    search_codes = [row.get("country") for row in items(search.get("items")) if isinstance(row, dict) and row.get("type") == "country"]
    if sorted(x for x in search_codes if isinstance(x, str)) != sorted(country_ids) or not all(isinstance(x, str) for x in search_codes):
        issue("blocker", "search-country-inventory-mismatch", path="data/global-search-index.json")
    calendar_rows = items(calendar.get("events"))
    if calendar.get("count") != len(calendar_rows):
        issue("blocker", "calendar-published-count-mismatch", path="data/global-events.json")
    calendar_seen = set()
    for row in calendar_rows:
        if (not isinstance(row, dict) or not isinstance(row.get("country"), str) or not COUNTRY.fullmatch(row["country"])
                or not isinstance(row.get("id"), str) or not RECORD_ID.fullmatch(row["id"])):
            issue("blocker", "invalid-calendar-row", path="data/global-events.json")
            continue
        ident = (row["country"], row["id"])
        record, in_archive = event_keys.get(ident, ({}, None))
        if ident in calendar_seen or in_archive is not False:
            issue("blocker", "calendar-row-not-unique-active-event", row["country"], "events", row["id"], "data/global-events.json")
        elif row.get("startDate") != (record.get("startDate") or record.get("date")):
            issue("blocker", "calendar-start-contradiction", row["country"], "events", row["id"], "data/global-events.json", "startDate")
        if row.get("href") != f'countries/{row["country"]}/events/{quote(row["id"])}.html':
            issue("blocker", "calendar-href-contradiction", row["country"], "events", row["id"], "data/global-events.json")
        calendar_seen.add(ident)

    sources = Counter()
    detail_issues = Counter()
    for rel in ["data/source-health.json", *sorted(str(path.relative_to(root)) for path in (root / "data/countries").glob("*/event-source-health.json"))]:
        report = read(rel, severity="review")
        for row in items(report.get("sources")):
            if not isinstance(row, dict):
                continue
            status = row.get("status")
            if isinstance(status, str):
                sources[status] += 1
            detail_info = row.get("detailIssues")
            if isinstance(detail_info, dict):
                for key, hits in detail_info.items():
                    detail_issues[key] += count(hits)
            if "detailCandidatesFound" in row:
                found = count(row["detailCandidatesFound"])
                attempted = count(row.get("detailPagesAttempted"))
                deferred = sum(count(detail_info.get(key)) for key in ("detail-budget", "rate-limited-deferred")) if isinstance(detail_info, dict) else 0
                # Root fetch/parser failures may return before evaluating any detail candidates.
                if (found or attempted or deferred) and found != attempted + deferred:
                    issue("review", "detail-budget-count-mismatch", path=rel)

    html_pages = sorted(path for path in root.rglob("*.html") if not set(path.relative_to(root).parts) & {".git", "node_modules", ".venv"})
    old_root = audit_site_links.ROOT
    try:
        audit_site_links.ROOT = root
        internal_links, external_discovered, broken_links = audit_site_links.audit_internal(html_pages)
    finally:
        audit_site_links.ROOT = old_root
    for entry in broken_links:
        issue("blocker", "internal-"+entry["error"], path=entry["page"])
    try:
        profiles = audit_profile_surfaces.audit(root)
        for error in profiles.get("errors", []):
            path, _, _ = error.partition(": ")
            # The existing auditor returns controlled diagnostic reasons, not field values.
            issue("blocker", "profile-surface-contract", path=path)
        profiles.pop("errors", None)
    except (OSError, UnicodeError, ValueError, TypeError, ParseError):
        profiles = {}
        issue("blocker", "profile-audit-could-not-run", path="sitemap.xml")

    issue_counts = Counter(x["severity"] for x in issues)
    return {
        "schemaVersion": 1,
        "asOf": as_of.isoformat(),
        "scope": "Offline structural and evidence-metadata audit. URLs and checked dates do not prove every claim; no live browsing or browser viewport tests.",
        "summary": {
            "countries": len(country_ids), "countryResearchStatuses": dict(country_counts),
            "recordsByDataset": {key: dict(value) for key, value in stats.items()},
            "activePublishedCalendarEvents": len(calendar_rows), "renderedHtmlPages": len(html_pages),
            "profileSurfaces": profiles, "blockers": issue_counts["blocker"], "reviewFindings": issue_counts["review"],
        },
        "byCountry": countries,
        "recordAudit": sorted(record_audit, key=lambda x: (x["country"], x["dataset"], x["recordId"])),
        "fieldCoverage": {kind: {field: dict(c) for field, c in fields.items()} for kind, fields in field_counts.items()},
        "sourceHealth": {
            "eventImportStatuses": dict(sources), "eventDetailIssueCounts": dict(detail_issues),
            "reachabilitySnapshotDate": calendar_snapshot.get("checkedAt"),
            "organizationsWithoutRegisteredEventSource": calendar_snapshot.get("organizationsWithoutSourceOnRecord"),
            "eventSourceReachabilityStatuses": calendar_snapshot.get("sourceStatusCounts"),
        },
        "linkHealth": {
            "internalLinksCheckedNow": internal_links, "internalLinkErrors": len(broken_links),
            "externalLinksDiscoveredNow": len(external_discovered), "externalSnapshotDate": link_snapshot.get("updated"),
            "externalSnapshotStatuses": dict(external_counts),
        },
        "issues": sorted(issues, key=lambda x: (x["severity"], x["code"], x.get("country", ""), x.get("dataset", ""),
                                                x.get("recordId", ""), x.get("field", ""), x.get("path", ""))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    parser.add_argument("--output", type=Path, help="Optional JSON report destination (local report, not a data source)")
    args = parser.parse_args()
    result = diagnose(args.root, args.as_of)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, sort_keys=True))
    return 1 if result["summary"]["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

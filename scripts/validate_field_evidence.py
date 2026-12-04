#!/usr/bin/env python3
"""Block new or changed public assertions lacking a dated field evidence entry."""
import argparse
import ipaddress
import json
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

SOURCE_FILES = re.compile(r"data/(?:countries/(?!at/)[a-z]{2}/)?(?:organizations|education)\.json\Z")
CLAIMS = {
    "name", "nameHu", "nameEn", "nameLocal", "displayName", "aliases", "founded", "history",
    "intro", "description", "summary", "activities", "targetGroups", "languages", "city", "region",
    "state", "country", "scope", "type", "entityClass", "address", "postalCode", "location",
    "lat", "lng", "lon", "latitude", "longitude", "coordinates", "legalName", "legalStatus",
    "website", "email", "phone", "contactUrl", "contact", "facebook", "instagram", "youtube",
    "social", "socialLinks", "wikipedia", "wikipediaUrl", "wikidata", "wikidataId",
    "calendarSources", "eventSources", "membership", "affiliations", "umbrellaOrganization",
    "organizer", "operator", "provider", "level", "ageGroups", "programs",
    "serviceLocations", "venue", "municipality", "established", "memberships", "socialProfiles",
}
MAX_EVIDENCE_AGE_DAYS = 90


def is_public_url(value):
    if not isinstance(value, str):
        return False
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if parts.scheme not in {"https", "http"} or not host or parts.username or parts.password:
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return "." in host and not host.lower().endswith((".localhost", ".local", ".internal", ".invalid", ".test"))
    except ValueError:
        return False


def evidence_ok(value, today):
    evidence = value if isinstance(value, list) else [value]
    if not evidence:
        return False
    for row in evidence:
        if not isinstance(row, dict) or not is_public_url(row.get("url")):
            return False
        try:
            checked = date.fromisoformat(row["checkedAt"])
        except (KeyError, ValueError, TypeError):
            return False
        if not 0 <= (today - checked).days <= MAX_EVIDENCE_AGE_DAYS:
            return False
    return True


def populated(value):
    return value is not None and value != "" and value != [] and value != {}


def records(doc):
    for key in ("organizations", "institutions", "education", "items"):
        if key in doc:
            return {r["id"]: r for r in doc[key]}
    raise ValueError("Missing canonical record array")


def problems(old_doc, new_doc, today):
    old = records(old_doc)
    for record_id, row in records(new_doc).items():
        previous = old.get(record_id, {})
        evidence = row.get("fieldEvidence")
        evidence = evidence if isinstance(evidence, dict) else {}
        for field in sorted((CLAIMS & row.keys()) - {"contact"}):
            if populated(row[field]) and row[field] != previous.get(field) and not evidence_ok(evidence.get(field), today):
                yield record_id, field
        contact = row.get("contact") if isinstance(row.get("contact"), dict) else {}
        prior_contact = previous.get("contact") if isinstance(previous.get("contact"), dict) else {}
        for field, value in sorted(contact.items()):
            key = field if field in {"email", "phone", "address"} else f"contact.{field}"
            if populated(value) and value != prior_contact.get(field) and not evidence_ok(evidence.get(key), today):
                yield record_id, key



def git(*args):
    return subprocess.run(["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout


def audit(base, today):
    git("rev-parse", "--verify", base + "^{commit}")
    for path in git("diff", "--diff-filter=AM", "--no-renames", "--name-only", "-z", base, "HEAD").decode().split("\0"):
        if not SOURCE_FILES.fullmatch(path):
            continue
        if subprocess.run(["git", "cat-file", "-e", f"{base}:{path}"], capture_output=True).returncode == 0:
            previous = json.loads(git("show", f"{base}:{path}"))
        else:
            previous = {"organizations": []}
        current = json.loads(git("show", f"HEAD:{path}"))
        for record_id, field in problems(previous, current, today):
            yield path, record_id, field


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="Pre-change commit; compare against the checked-out commit")
    args = parser.parse_args()
    issues = list(audit(args.base, datetime.now(timezone.utc).date()))
    for path, record_id, field in issues:
        print(f"{path}: {record_id}.{field}: missing, invalid or >{MAX_EVIDENCE_AGE_DAYS}d fieldEvidence")
    print(f"DÖR changed-field evidence gate: {len(issues)} unresolved assertion(s)")
    return bool(issues)


if __name__ == "__main__":
    raise SystemExit(main())

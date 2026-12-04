#!/usr/bin/env python3
"""Check review metadata for new or modified informal-public organization profiles."""
import argparse
from datetime import date, datetime, timezone
import json
import subprocess
from urllib.parse import urlsplit
from validate_field_evidence import SOURCE_FILES, evidence_ok, git, is_public_url, records

FORMS = {"registered-association", "public-institution", "faith-community", "informal-public", "other", "unknown"}
ORGANIZER = {"name", "locality", "hungarian-community", "activity"}
CORROBORATOR = {"name", "locality", "hungarian-community"}
IDENTITY_FIELDS = {"name","aliases","city","region","country","scope","intro","website","calendarSources","organizationForm","civicEvidence"}


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def analyze(row, today, fresh=True):
    scope = row.get("organizationForm")
    if scope is not None and (not isinstance(scope, str) or scope not in FORMS):
        return "invalid-organization-form"
    if scope != "informal-public":
        return None

    # These are review records, not independent technical assertions that the URLs prove the claim.
    proof = row.get("civicEvidence")
    if not isinstance(proof, dict):
        return "missing-civic-evidence"
    activity = parse_date(proof.get("lastPublicActivityDate"))
    if not activity or activity > today or (fresh and (today - activity).days > 548):
        return "current-public-activity-not-documented"
    organizer, corroborator = proof.get("organizerSource"), proof.get("independentSource")
    if not all(isinstance(item, dict) and is_public_url(item.get("url"))
               and (date_value := parse_date(item.get("checkedAt"))) and date_value <= today
               and (not fresh or evidence_ok(item, today)) for item in (organizer, corroborator)):
        return "missing-current-civic-sources"
    listed = {source.get("url") for source in (row.get("evidenceSources") or []) if isinstance(source, dict)}
    if not {organizer["url"], corroborator["url"]} <= listed:
        return "civic-sources-not-cited-in-profile"

    def operator(item):
        value = item.get("operator")
        return " ".join(value.casefold().split()) if isinstance(value,str) else ""

    def host(item):
        return (urlsplit(item["url"]).hostname or "").casefold().removeprefix("www.")

    if not operator(organizer) or not operator(corroborator) or operator(organizer)==operator(corroborator) or host(organizer)==host(corroborator):
        return "independent-operators-not-documented"

    def claims(item):
        raw = item.get("supports")
        return {key for key in raw if isinstance(key, str)} if isinstance(raw, list) else set()

    if not ORGANIZER <= claims(organizer) or not CORROBORATOR <= claims(corroborator):
        return "civic-identity-or-locality-not-backed"
    if organizer.get("role") != "public-organizer" or corroborator.get("role") not in {"institutional", "municipal", "venue", "independent-editorial"}:
        return "invalid-civic-source-role"
    return None


def has_civic_documentation(row):
    """Publication shape check; aging proof is reviewed, not silently deleted."""
    return row.get("organizationForm") == "informal-public" and analyze(
        row, datetime.now(timezone.utc).date(), fresh=False
    ) is None


def audit(base, today):
    git("rev-parse", "--verify", base + "^{commit}")
    for path in git("diff", "--diff-filter=AM", "--no-renames", "--name-only", "-z", base, "HEAD").decode().split("\0"):
        if not path.endswith("/organizations.json") or not SOURCE_FILES.fullmatch(path):
            continue
        try:
            previous=records(json.loads(git("show",f"{base}:{path}")))
        except subprocess.CalledProcessError:
            previous={}
        current=records(json.loads(git("show",f"HEAD:{path}")))
        for rid,row in current.items():
            older=previous.get(rid)
            if older and all(row.get(field)==older.get(field) for field in IDENTITY_FIELDS):
                continue
            if (problem:=analyze(row,today)):
                yield path,rid,problem


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",required=True)
    inputs=parser.parse_args()
    errors=list(audit(inputs.base,datetime.now(timezone.utc).date()))
    for path,rid,issue in errors:
        print(f"{path}: {rid}: {issue}")
    print(f"DÖR informal civic publication gate: {len(errors)} unresolved case(s)")
    return bool(errors)


if __name__=="__main__":
    raise SystemExit(main())

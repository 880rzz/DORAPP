"""Render only editor-approved, matching organization profile confirmations."""
from datetime import date
import hashlib
import json
import re


def profile_digest(record):
    snapshot = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(snapshot.encode("utf-8")).hexdigest()


FIELDS = {"status", "channel", "confirmedOn", "profileSha256"}


def approved_date(entry):
    if not isinstance(entry, dict) or set(entry) != FIELDS:
        return None
    if entry["status"] != "editor-approved" or entry["channel"] != "verified-official-channel":
        return None
    stamp, digest = entry["confirmedOn"], entry["profileSha256"]
    if not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
        return None
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return None
    try:
        return date.fromisoformat(stamp)
    except ValueError:
        return None


def load_confirmations(path):
    if not path.exists():
        return {}
    registry = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(registry, dict) or set(registry) != {"version", "countries"}
            or registry["version"] != 1 or not isinstance(registry["countries"], dict)):
        raise ValueError("Invalid organization confirmation registry")
    for iso, rows in registry["countries"].items():
        if not re.fullmatch(r"[a-z]{2}", iso) or not isinstance(rows, dict):
            raise ValueError("Invalid country in organization confirmation registry")
        for ident, entry in rows.items():
            if not re.fullmatch(r"[\w.-]{1,160}", ident) or approved_date(entry) is None:
                raise ValueError("Invalid or nonpublic field in organization confirmation registry")
    return registry["countries"]


def confirmation_badge(registry, iso, record, *, today=None):
    if not record.get("id") or record.get("entityClass") == "activity" or record.get("status") in {
        "candidate", "unverified", "needs-review", "needs_review"
    }:
        return ""
    country = registry.get(iso)
    entry = country.get(record["id"]) if isinstance(country, dict) else None
    confirmed = approved_date(entry)
    if confirmed is None or confirmed > (today or date.today()) or entry["profileSha256"] != profile_digest(record):
        return ""
    return (
        '<p class="org-confirmation-badge" data-organization-confirmed>'
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="9.25"/><path d="m8 12.2 2.5 2.5 5.5-5.5"/></svg>'
        '<span>Szervezet által visszaigazolt adatlap'
        f' · <time datetime="{confirmed.isoformat()}">{confirmed.strftime("%Y. %m. %d.")}</time></span></p>'
    )

"""Apply the same record-level evidence threshold in discovery and the sitemap."""
from datetime import date
from validate_field_evidence import is_public_url

HELD = {"candidate", "unverified", "needs-review", "needs_review", "draft", "withdrawn", "rejected"}
TRUSTED = {"official", "institutional", "government", "registry"}

def public_education(item, country_reviewed):
    if (not item.get("id") or not item.get("name") or
            item.get("status") in HELD):
        return False
    if country_reviewed:
        return True
    # A recorded review of this specific school is independent of the national survey.
    try:
        date.fromisoformat(item.get("verifiedAt") or "")
    except (ValueError, TypeError):
        return False
    return bool(item.get("city") and any(
        isinstance(source, dict) and source.get("type") in TRUSTED
        and is_public_url(source.get("url"))
        for source in (item.get("evidenceSources") or [])
    ))

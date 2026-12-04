"""Public, structured fields shared by the DÖR search and calendar generators."""

from pathlib import Path
import json
import re

from validate_field_evidence import is_public_url


PUBLIC_SOURCE_TYPES = {"official", "government", "institutional"}


def strings(values):
    """Deduplicate nonempty, source-supplied strings, preserving order."""
    if isinstance(values, str):
        values = [values]
    return list(dict.fromkeys(value.strip() for value in (values or [])
                              if isinstance(value, str) and value.strip()))


def read_taxonomy(path: Path, key):
    try:
        definitions = json.loads(path.read_text(encoding="utf-8")).get(key, [])
    except (OSError, ValueError):
        return {}
    return {entry["id"]: entry["label"] for entry in definitions
            if isinstance(entry, dict) and isinstance(entry.get("id"), str)
            and isinstance(entry.get("label"), str)}


def category_fields(values, definitions):
    """Keep canonical IDs separate from their display/search labels."""
    ids = strings(values)
    return {
        "categoryIds": ids,
        "categories": [definitions.get(value, value) for value in ids],
    } if ids else {}


def event_category_fields(event, definitions):
    # The canonical country event data uses programCategories, not categories.
    return category_fields(event.get("programCategories") or event.get("categories"), definitions)


def public_location(value):
    """Suppress virtual meeting URLs and explicitly private or conditional locations."""
    if not isinstance(value, str):
        return ""
    value = re.sub(r"\\+,", ",", value.strip())
    lower = value.casefold()
    if any(marker in lower for marker in (
        "https://", "http://", "@", "mailto:", "tel:", "privát", "magánlak", "magáncím",
        "private", "résztvevőknek", "bejelentkezés után", "jelentkezés után",
        "after registration", "invite only",
    )):
        return ""
    return value


def public_organization_fields(entity):
    """Search public service locations, not arbitrary mailing or contact addresses.

    A profile's generic address is not proof of a visitor-facing location. For
    institutions it can be used if supported by an eligible public source. Do
    not amplify honorary consulate addresses, even if a public listing carries
    them. Explicit public service-location objects can provide their own address.
    """
    sources = entity.get("evidenceSources") or []
    supported = any(isinstance(source, dict) and source.get("type") in PUBLIC_SOURCE_TYPES
                    and is_public_url(source.get("url")) for source in sources)
    venue = []
    cities = []
    if supported:
        for location in entity.get("serviceLocations") or []:
            if not isinstance(location, dict) or location.get("private") or location.get("public") is False:
                continue
            city = public_location(location.get("city"))
            address = public_location(location.get("address"))
            if city:
                cities.append(city)
            if address:
                venue.append(address)
        institution = entity.get("entityClass") in {"institution", "host-institution"}
        description = str(entity.get("type") or "").casefold()
        if (institution and "tiszteletbeli" not in description and "honorary" not in description
                and not entity.get("privateAddress") and entity.get("addressPublic") is not False):
            address = public_location(entity.get("address"))
            if address:
                venue.insert(0, address)
    values = {}
    if venue:
        values["addresses"] = strings(venue)
    if cities:
        values["serviceCities"] = strings(cities)
    return values


def public_event_address(event):
    """Keep the original published public event address, not internal logistics."""
    if event.get("private") or event.get("addressPublic") is False:
        return ""
    if not is_public_url(event.get("sourceUrl")):
        return ""
    mode = str(event.get("attendanceMode") or "").split("/")[-1]
    if mode == "OnlineEventAttendanceMode":
        return ""
    if event.get("venue") and not public_location(event.get("venue")):
        return ""
    return public_location(event.get("address"))

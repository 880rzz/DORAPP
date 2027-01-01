"""Schema helpers for evidence-backed public DORAPP leaf profiles."""
import re
from datetime import date, datetime
from urllib.parse import urlsplit

BASE = "https://www.diaszporaterkep.hu"
PUBLISHER_ID = BASE + "/#publisher"
PUBLISHER = {
    "@type": "Organization",
    "@id": PUBLISHER_ID,
    "name": "Ungarischer Kunst und Kultur Verein • Wien",
    "alternateName": "UKKV Wien",
    "url": "https://www.ukkv.at/",
    "email": "dor@ukkv.at",
    "description": "Alapítás alatt álló bécsi egyesületi kezdeményezés, amelynek projektje a DÖR.",
}
# Rich cross-site publisher identification on the two primary discovery surfaces.
# Detail pages keep the same stable DÖR publisher ID and compact representation.
PUBLISHER_ENTITY = {
    **PUBLISHER,
    "sameAs": "https://www.ukkv.at/#ukkv",
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "Schwedenplatz 2 / Laurenzenberg 5, Top 8–9",
        "postalCode": "1010",
        "addressLocality": "Wien",
        "addressCountry": "AT",
    },
    "contactPoint": {
        "@type": "ContactPoint",
        "email": PUBLISHER["email"],
        "contactType": "editorial contact",
        "availableLanguage": "hu",
        "url": BASE + "/bekuldes/",
    },
}
SOCIAL_IMAGE = BASE + "/assets/dor-social-card-v3.jpg"
SOCIAL_IMAGE_ALT = "DORAPP – Magyar diaszpóra-térkép"


EVENT_STATUS_LABELS = {
    "https://schema.org/EventCancelled": "Elmarad",
    "https://schema.org/EventPostponed": "Elhalasztva",
    "https://schema.org/EventRescheduled": "Új időpontra helyezve",
    "https://schema.org/EventMovedOnline": "Online helyszínre áthelyezve",
}


def public_http_url(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parts = urlsplit(value)
        return bool(parts.scheme in {"http", "https"} and parts.hostname and not parts.username)
    except ValueError:
        return False


def plain(value):
    return value.strip() if isinstance(value, str) else ""


def profile_geo(item, country, region, *, address_visible=False):
    """Distinguish a documented administrative location from coverage and a full address."""
    result = {}
    city = plain(item.get("city"))
    country_node = {"@type": "Country", "name": country}
    if city and "/" not in city and city.casefold() not in {
        country.casefold(), "online", "országos", "ismeretlen", "nincs megadva", "-",
    }:
        result["location"] = {"@type": "City", "name": city, "containedInPlace": country_node}
    address = plain(item.get("address"))
    if address_visible and address and address.casefold() not in {
        country.casefold(), city.casefold(), "online", "ismeretlen", "nincs megadva", "-",
    }:
        # The catalogue gives a formatted address, not decomposed postal fields.
        result["address"] = address
    if item.get("scope") == "national":
        result["areaServed"] = country_node
    elif item.get("scope") in {"regional", "statewide"} and region:
        result["areaServed"] = {
            "@type": "AdministrativeArea", "name": region, "containedInPlace": country_node,
        }
    return result


def same_entity_urls(item, wiki):
    """Prefer verified Wikipedia identity and explicitly self-owned profiles over evidence links."""
    channels = [ch for ch in item.get("publicChannels", []) if isinstance(ch, dict)]
    excluded = {ch.get("url") for ch in channels if ch.get("ownership") not in {None, "self"}}
    official = item.get("website")
    own_channels = [
        ch.get("url") for ch in channels
        if ch.get("ownership") == "self"
        and ch.get("kind") not in {"ticketing-profile", "historical-email", "media-profile", "official-program-archive"}
    ]
    linked = [*wiki, *(item.get(k) for k in ("facebook", "instagram", "youtube", "linkedin")), *own_channels]
    return [
        url for url in dict.fromkeys(linked)
        if public_http_url(url) and url not in excluded and url != official
        and not re.search(r"/(?:posts|status|reel|videos|watch)(?:[/?#]|$)", urlsplit(url).path, re.I)
    ]


def iso_date_or_datetime(value):
    """Recognize source dates without inferring an offset, exact time, or day."""
    value = plain(value)
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            date.fromisoformat(value)
        elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?", value):
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            return ""
    except ValueError:
        return ""
    return value


def verified_event_schema(record, url, name, country):
    """Only mark up documented events with a dated primary source and an actual venue."""
    if record.get("multipleVenues") is True:
        # The source describes an itinerary, not an event at one postal address.
        return None
    start = iso_date_or_datetime(record.get("startDate") or record.get("date"))
    if not (
        start and iso_date_or_datetime(record.get("verifiedAt"))
        and public_http_url(record.get("sourceUrl"))
    ):
        return None
    address = plain(record.get("address")).replace(r"\,", ",")
    venue = plain(record.get("venue")).replace(r"\,", ",")
    unsupported_location = {"-", "tba", "tbc", "online", "ismeretlen", "nincs megadva", "hamarosan"}
    mode = str(record.get("attendanceMode") or "")
    if mode == "https://schema.org/OnlineEventAttendanceMode":
        if not (public_http_url(venue) and venue.startswith("https://")
                and re.search(r"T.*(?:Z|[+-][0-9]{2}:[0-9]{2})$", start)):
            return None
        location = {"@type": "VirtualLocation", "url": venue}
    else:
        if mode.endswith("/MixedEventAttendanceMode") or public_http_url(venue):
            return None
        venue = venue if venue.casefold() not in unsupported_location else ""
        address = address if address.casefold() not in unsupported_location else ""
        city = plain(record.get("city"))
        # A city-only value may just be the organizer's city rather than an event venue.
        if not address and (not venue or venue.casefold() == city.casefold()):
            return None
        location = {"@type": "Place"}
        if venue:
            location["name"] = venue
        if address:
            # Google supports a complete formatted address as PostalAddress.name.
            # Keep source formatting instead of guessing its components.
            location["address"] = {"@type": "PostalAddress", "name": address}
        elif city:
            location["containedInPlace"] = {
                "@type": "City", "name": city, "containedInPlace": {"@type": "Country", "name": country},
            }
    event = {"@type": "Event", "@id": url + "#event", "mainEntityOfPage": {"@id": url + "#page"},
             "name": name, "url": url, "startDate": start, "location": location}
    if location["@type"] == "VirtualLocation":
        event["eventAttendanceMode"] = mode
    status = record.get("eventStatus")
    if status in EVENT_STATUS_LABELS and (not status.endswith("/EventMovedOnline") or location["@type"] == "VirtualLocation"):
        event["eventStatus"] = status
    end = iso_date_or_datetime(record.get("endDate"))
    if end:
        event["endDate"] = end
    description = plain(record.get("description"))
    if description:
        event["description"] = description
    organizer = plain(record.get("organizer"))
    if organizer:
        event["organizer"] = {"@type": "Organization", "name": organizer}
    return event


def profile_title(name, place, day=None, *, education=False):
    """Retain the whole name. Do not repeat the locality or a service category."""
    parts = [str(name).strip()]
    if place and not re.search(r"(?<!\w)"+re.escape(place)+r"(?!\w)", parts[0], re.IGNORECASE):
        parts.append(place)
    if day:
        parts.append(day[:10])
    title = " · ".join(parts)
    if education and len(title) < 40 and not re.search(r"iskola|óvoda|oktatás|tanoda|nyelv|képzés|kurzus", title, re.I):
        title += " · Magyar oktatás"
    return title + " | DÖR" if len(title) <= 58 else title


def profile_snippet(name, summary, place="", when="", limit=160):
    """Keep snippets distinct without truncating visible content or structured data."""
    text = " ".join(str(summary or "").split())
    name = " ".join(str(name).split())
    parts = []
    if when:
        parts.append(when[:16].replace("T", " "))
    if place and place.casefold() not in name.casefold() and place.casefold() not in text[:85].casefold():
        parts.append(place)
    if name and name.casefold() not in text[:110].casefold() and len(name) < 90:
        parts.append(name)
    if parts:
        text = " · ".join(parts) + (" – " + text if text else "")
    if len(text) <= limit:
        return text
    fragment = text[:limit - 1]
    sentences = [m.start()+1 for m in re.finditer(r"[.!?](?=\s+[A-ZÁÉÍÓÖŐÚÜŰ])", fragment) if m.start() >= 84]
    if sentences:
        return fragment[:sentences[-1]]
    return fragment.rsplit(" ", 1)[0].rstrip(" ,.:–-/") + "…"

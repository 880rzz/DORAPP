"""Explicit, reviewed event aliases; never fuzzy-merge separate occurrences."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.diaszporaterkep.hu"
RULES = json.loads((ROOT / "data/event-aliases.json").read_text(encoding="utf-8"))


def event_alias_records(country, known_ids):
    return {old: rule["id"] for old, rule in RULES.get(country, {}).items() if rule["id"] in known_ids}


def normalize_event_alias(record, country):
    rule = RULES.get(country, {}).get(record.get("id"))
    if not rule:
        return record
    fields = {**record, "organizationId": record.get("organizationId") or record.get("organizerId")}
    if any(fields.get(key) != rule[key] for key in ("sourceUrl", "startDate", "organizationId", "city")):
        raise ValueError(f"Event alias evidence no longer matches: {record['id']}")
    return {**record, "id": rule["id"], "name": rule["name"]}


def write_event_alias_pages(folder, country, known_ids):
    for old, preferred in event_alias_records(country, known_ids).items():
        target = BASE + "/countries/" + country + "/events/" + quote(preferred, safe="") + ".html"
        source = (folder / (preferred + ".html")).read_text(encoding="utf-8")
        source = source.replace(BASE + "/countries/" + country + "/events/" + preferred + ".html", target)
        source, count = re.subn(r'<meta name="robots" content="[^"]+">', '<meta name="robots" content="noindex,follow">', source, count=1)
        if count != 1 or f'<link rel="canonical" href="{target}">' not in source:
            raise ValueError(f"Alias target missing canonical or robots: {preferred}")
        source = source.replace("</head>", f'<meta http-equiv="refresh" content="0;url={escape(target, quote=True)}"></head>', 1)
        source = re.sub(r'(<main\b[^>]*>)', lambda m: m[1]+f'<p><a href="{escape(target, quote=True)}">Tovább az egyesített programadatlapra →</a></p>', source, count=1)
        (folder / (old + ".html")).write_text(source, encoding="utf-8")

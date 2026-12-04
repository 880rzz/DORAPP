#!/usr/bin/env python3
"""Build a bounded editorial queue from public RSS; never publish organizations."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RSS_LIMIT = 800_000
NEWS = "https://news.google.com/rss/search?"
LOCAL = {
    "at": ("de", "österreich", "ungarische Initiative Treffen Kulturverein"),
    "de": ("de", "Deutschland", "ungarische Initiative Stammtisch Verein"),
    "ch": ("de", "Schweiz", "ungarische Gemeinschaft Stammtisch Verein"),
    "fr": ("fr", "France", "communauté hongroise association rencontres"),
    "be": ("fr", "Belgique", "communauté hongroise association rencontres"),
    "es": ("es", "España", "comunidad húngara asociación encuentros"),
    "ar": ("es", "Argentina", "comunidad húngara asociación encuentros"),
    "cl": ("es", "Chile", "comunidad húngara asociación encuentros"),
    "uy": ("es", "Uruguay", "comunidad húngara asociación encuentros"),
    "py": ("es", "Paraguay", "comunidad húngara asociación encuentros"),
    "it": ("it", "Italia", "comunità ungherese associazione incontri"),
    "nl": ("nl", "Nederland", "Hongaarse gemeenschap vereniging ontmoeting"),
}
GROUP_SIGNAL = re.compile(
    r"(?i)\b(?:magyar\w*|hungarian\w*|ungarisch\w*|hongrois\w*|húngar\w*|ungheres\w*|hongaar\w*)\b"
)
MAX_COUNTRIES = 4
MAX_PER_QUERY = 6


def text(value, limit=200):
    return " ".join((value or "").split())[:limit]


def query_plan(country):
    names = country.get("name") or {}
    code = country["iso2"]
    en = text(names.get("en") or code.upper(), 80).replace('"', "")
    hu = text(names.get("hu") or en, 80).replace('"', "")
    result = [
        ("hu", "HU", "formal", f'"{hu}" magyar egyesület kulturális központ'),
        ("hu", "HU", "civic", f'"{hu}" magyar klub találkozó közösségi kör'),
        ("en", {"gb": "GB", "au": "AU", "ca": "CA"}.get(code, "US"),
         "civic", f'"{en}" Hungarian community meetup cultural group'),
    ]
    if code in LOCAL:
        lang, local_name, terms = LOCAL[code]
        result.append((lang, code.upper(), "local-mixed", f'"{local_name}" {terms}'))
    return result


def read_public_rss(query, lang, market):
    target = NEWS + urlencode({"q": query, "hl": lang, "gl": market, "ceid": market + ":" + lang})
    req = Request(target, headers={"Accept": "application/rss+xml, application/xml",
                                   "User-Agent": "DORAPP civic candidate discovery/1.0"})
    with urlopen(req, timeout=12) as result:
        payload = result.read(RSS_LIMIT + 1)
    if len(payload) > RSS_LIMIT or b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("Unsupported RSS document")
    return payload


def parse_rss(xml):
    root = ET.fromstring(xml)
    rows = []
    for item in root.findall("./channel/item")[:24]:
        title = text(item.findtext("title"))
        url = text(item.findtext("link"), 1000)
        if not title or not GROUP_SIGNAL.search(title) or not valid_result_url(url):
            continue
        rows.append((title, url, text(item.findtext("source")), text(item.findtext("pubDate"), 80)))
        if len(rows) == MAX_PER_QUERY:
            break
    return rows


def valid_result_url(url):
    try:
        parts = urlsplit(url)
        # Keep the publisher search-result URL, not a crawler target to follow.
        return (parts.scheme == "https" and parts.hostname == "news.google.com"
                and parts.username is None and parts.password is None and parts.path.startswith("/rss/articles/"))
    except ValueError:
        return False


def discover(registry, selected, as_of, reader=read_public_rss):
    countries = {c["iso2"]: c for c in registry.get("countries", [])}
    picked = list(dict.fromkeys(code for code in selected if code in countries))[:MAX_COUNTRIES]
    checks, candidates = [], {}
    for iso in picked:
        for lang, market, lane, query in query_plan(countries[iso]):
            row = {"country": iso, "lane": lane, "language": lang, "query": query}
            try:
                hits = parse_rss(reader(query, lang, market))
                row.update(status="source-returned", matches=len(hits))
            except Exception as exc:
                row.update(status="source-unavailable", matches=0, errorType=type(exc).__name__)
                hits = []
            checks.append(row)
            for title, url, publisher, published in hits:
                item = candidates.setdefault((iso, url), {
                    "countryQueryHint": iso, "title": title, "publicDiscoveryUrl": url,
                    "publisherLabel": publisher, "publicationDateText": published,
                    "status": "lead-only", "lanes": [],
                })
                if lane not in item["lanes"]:
                    item["lanes"].append(lane)
    return {
        "schemaVersion": 1, "checkedAt": as_of, "countriesAttempted": picked,
        "queryChecks": checks, "candidates": list(candidates.values()),
        "scope": "public editorial leads only; no identity, legal form, activity or geographic proof",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--country", action="append", default=[], help="Optional explicit ISO country; otherwise research-state batch")
    args = parser.parse_args()
    data = args.root / "data"
    if args.output.resolve().is_relative_to(args.root.resolve()):
        parser.error("Use an external output path; unreviewed candidates must not be written into the published tree")
    registry = json.loads((data / "global.json").read_text(encoding="utf-8"))
    state = json.loads((data / "research-state.json").read_text(encoding="utf-8")) if not args.country else {}
    selected = args.country or state.get("countriesAttempted", [])
    result = discover(registry, selected, datetime.now(timezone.utc).isoformat())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Civic editorial discovery: {len(result['countriesAttempted'])} countries; "
          f"{len(result['queryChecks'])} queries, {len(result['candidates'])} unverified leads")


if __name__ == "__main__":
    main()

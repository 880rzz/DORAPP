#!/usr/bin/env python3
"""Check DORAPP's typed publication graph without claiming semantic verification."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import parse_qs, unquote, urlsplit
from xml.etree import ElementTree

from event_time import instant, upcoming
from profile_evidence import austria_canonical
from public_education import public_education

try:
    from validate_civic_records import has_civic_documentation
except ImportError:
    # Older standalone fixtures have no civic gate. Never infer civic eligibility there.
    def has_civic_documentation(_row):
        return False


ROOT = Path(__file__).resolve().parents[1]
HOST = "www.diaszporaterkep.hu"
READY = {"reviewed", "verified-zero"}
PRIVATE = {"candidate", "unverified", "needs-review", "needs_review"}
CATALOG = {
    "organizations": (("organizations", "items"), "szervezetek"),
    "education": (("institutions", "education", "items"), "oktatas"),
    "events": (("events", "items"), "esemenyek"),
}
ISO = re.compile(r"[a-z]{2}\Z")
ID = re.compile(r"[\w-]+\Z")


def rows(doc, *keys):
    for key in keys:
        if isinstance(doc.get(key), list):
            return doc[key]
    return []


def as_list(value):
    return value if isinstance(value, list) else []


def norm(value):
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(value or ""))
                   if not unicodedata.combining(ch)).casefold().strip()


def country_name(row):
    names = row.get("name") if isinstance(row.get("name"), dict) else {}
    return names.get("hu") or names.get("en") or row["iso2"].upper()


def canonical_route(kind, country, entity_id):
    return f"countries/{country}/{kind}/{entity_id}.html"


def route(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        split = urlsplit(value)
        if split.netloc and (split.netloc != HOST or split.scheme != "https"):
            return None
        if split.scheme and not split.netloc or split.fragment:
            return None
        path = unquote(split.path).lstrip("/")
        if not path or "\\" in path or any(x in (".", "..") for x in path.split("/")):
            return None
        return path, parse_qs(split.query, keep_blank_values=True)
    except ValueError:
        return None


def is_public_org(row):
    return row.get("entityClass") != "activity" and row.get("status") not in PRIVATE


def can_find_org(row, country):
    return is_public_org(row) and (
        country.get("researchStatus") in READY or
        has_civic_documentation(row) or
        bool(row.get("profileVerifiedAt") and any(
            isinstance(ref, dict) and ref.get("url") and ref.get("type") in {"official", "government", "institutional", "registry"}
            for ref in as_list(row.get("evidenceSources"))
        ))
    )


def key_for_index(row):
    kind = row.get("type")
    sub = row.get("subtype")
    if kind == "organization" and sub == "education":
        return "education"
    if sub:
        return None
    return {"country": "country", "organization": "organizations", "program": "events",
            "city": "city", "activity": "activity"}.get(kind) if isinstance(kind, str) else None


class LinkedPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical = []
        self.robots = []
        self.redirects = []
        self.graph = []
        self.script = None

    def handle_starttag(self, tag, attrib):
        a = dict(attrib)
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href"))
        if tag == "meta" and (a.get("name") or "").lower() == "robots":
            self.robots.append(a.get("content") or "")
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "refresh":
            self.redirects.append(a.get("content") or "")
        if tag == "script" and a.get("type") == "application/ld+json":
            self.script = ""

    def handle_data(self, data):
        if self.script is not None:
            self.script += data

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            body, self.script = self.script, None
            try:
                payload = json.loads(body)
                if isinstance(payload, dict):
                    self.graph.extend(as_list(payload.get("@graph")) or [payload])
            except ValueError:
                pass


def audit(root, *, as_of=None):
    root = Path(root).resolve()
    findings = []
    summary = Counter()
    inventory = Counter()
    exclusions = Counter()
    relation_kinds = Counter()
    expected_index = {}
    actual_index = {}
    _parsed = {}

    def add(severity, code, country=None, kind=None, item=None, field=None, target=None):
        value = {"severity": severity, "code": code, "country": country, "kind": kind, "id": item, "field": field, "target": target}
        findings.append({k: v for k, v in value.items() if v is not None})

    def read(rel, required=True):
        try:
            doc = json.loads((root / rel).read_text(encoding="utf-8"))
            if not isinstance(doc, dict):
                raise ValueError
            return doc
        except FileNotFoundError:
            if required:
                add("blocker", "missing-input", target=rel)
        except (OSError, UnicodeError, ValueError):
            add("blocker", "invalid-input", target=rel)
        return {}

    def parse(rel):
        if rel not in _parsed:
            try:
                p = LinkedPage()
                p.feed((root / rel).read_text(encoding="utf-8"))
                _parsed[rel] = p
            except (OSError, UnicodeError):
                _parsed[rel] = None
        return _parsed[rel]

    def page_canonical(rel, expected, iso, kind, ident):
        data = parse(rel)
        if data is None:
            add("blocker", "missing-typed-public-page", iso, kind, ident, target=rel)
        elif [route(x) for x in data.canonical] != [(expected, {})] or not all(
            isinstance(x, str) and x.startswith(f"https://{HOST}/") for x in data.canonical
        ):
            add("blocker", "canonical-target-mismatch", iso, kind, ident, target=rel)
        else:
            summary["matchingCanonicalRoutes"] += 1
        return data

    registry = read("data/global.json")
    search = read("data/global-search-index.json")
    calendar = read("data/global-events.json")
    if as_of is None:
        as_of = instant(calendar.get("generatedAt")) or datetime.now(timezone.utc)
    enc = read("data/encyclopedia.json", required=False)
    event_aliases = read("data/event-aliases.json", required=False)
    source_feed = read("data/member-programs-ecosystem.json", required=False)

    sitemap_routes = set()
    try:
        locs = ElementTree.parse(root / "sitemap.xml").getroot().findall(
            "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        )
        sitemap_routes = {target[0] for x in locs if (target := route(x.text))}
    except (OSError, ElementTree.ParseError):
        add("blocker", "invalid-sitemap", target="sitemap.xml")

    countries, entities, archives, source_docs = {}, {}, set(), {}
    country_regions = {}
    for c in as_list(registry.get("countries")):
        if not isinstance(c, dict) or not isinstance(c.get("iso2"), str) or not ISO.fullmatch(c["iso2"]):
            add("blocker", "invalid-country-node")
            continue
        iso = c["iso2"]
        if iso in countries:
            add("blocker", "duplicate-country-node", iso)
            continue
        countries[iso] = c
        inventory["countries"] += 1
        page_canonical(f"countries/{iso}/index.html", f"countries/{iso}/", iso, "country", iso)
        if c.get("route") != f"countries/{iso}/":
            add("blocker", "country-registry-route-mismatch", iso)
        ready = c.get("researchStatus") in READY
        if ready != (f"countries/{iso}/" in sitemap_routes):
            add("blocker", "country-sitemap-scope-mismatch", iso)
        for kind, (keys, _) in CATALOG.items():
            path = f"data/{kind}.json" if iso == "at" else f"data/countries/{iso}/{kind}.json"
            doc = read(path, required=iso == "at")
            source_docs[iso, kind] = doc
            if kind == "organizations":
                country_regions[iso] = {str(r["id"]): str(r.get("name") or r["id"]) for r in
                                        (rows(doc, "states") or rows(doc, "regions")) if isinstance(r, dict) and "id" in r}
            for archived, records in ((False, rows(doc, *keys)), (True, rows(doc, "archive") if kind == "events" else [])):
                for entry in records:
                    if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not ID.fullmatch(entry["id"]):
                        add("blocker", "invalid-typed-id", iso, kind)
                        continue
                    ident = entry["id"]
                    key = (iso, kind, ident)
                    if key in entities:
                        add("blocker", "duplicate-typed-record", iso, kind, ident)
                        continue
                    entities[key] = entry
                    inventory[kind] += 1
                    if archived:
                        archives.add(key)
                        inventory["archivedEvents"] += 1
                    if entry.get("country") and str(entry["country"]).lower() != iso:
                        add("blocker", "country-conflicts-with-typed-record", iso, kind, ident, "country")

    def index_item(iso, kind, ident, path, label, query=None, start=None):
        expected_index[iso, kind, ident] = (path, query or {}, label, start)

    for iso, c in countries.items():
        index_item(iso, "country", iso, f"countries/{iso}/", country_name(c))

    parent_edges = {}
    related = defaultdict(Counter)
    cities, activities = defaultdict(dict), defaultdict(dict)

    def verify_relation(iso, kind, ident, field, target_kind, raw_target, severity="blocker"):
        relation_kinds[field] += 1
        if not isinstance(raw_target, str) or not ID.fullmatch(raw_target):
            add(severity, "invalid-internal-relation-id", iso, kind, ident, field)
            return
        target = (iso, target_kind, raw_target)
        if target not in entities:
            add(severity, "missing-internal-relation-target", iso, kind, ident, field, raw_target)
        elif (kind, ident) == (target_kind, raw_target):
            add(severity, "self-referential-relation", iso, kind, ident, field, raw_target)
        else:
            related[iso][field] += 1
            if target_kind == "organizations" and not is_public_org(entities[target]):
                if iso == "at" and (root / f"szervezetek/{raw_target}.html").is_file():
                    exclusions["austria-legacy-only-relation-target"] += 1
                else:
                    add("review", "relation-target-not-public", iso, kind, ident, field, raw_target)

    def inspect_alias_page(path, target, iso, ident):
        data = page_canonical(path, target, iso, "event-alias", ident)
        if data is None:
            return
        if not any("noindex" in set(x.lower().replace(" ", "").split(",")) for x in data.robots):
            add("blocker", "event-alias-indexable", iso, "event-alias", ident, target=path)
        ok = [route(x.split("=", 1)[1]) for x in data.redirects if re.match(r"^0\s*;\s*url\s*=", x, re.I)]
        if ok != [(target, {})]:
            add("blocker", "event-alias-redirect-mismatch", iso, "event-alias", ident, target=path)

    # Traverse in deterministic registry/dataset order; repeated city/activity terms use the same last spelling as the build.
    for (iso, kind, ident), entry in entities.items():
        c = countries[iso]
        ready = c.get("researchStatus") in READY
        archived = (iso, kind, ident) in archives
        path = canonical_route(kind, iso, ident)
        city = entry.get("city")
        label = entry.get("name") or (entry.get("title") if kind == "events" else None)
        public = kind != "organizations" or is_public_org(entry)
        if public:
            page = page_canonical(path, path, iso, kind, ident)
            if page is not None and kind in {"organizations", "education"}:
                nodes = [node for node in page.graph if isinstance(node, dict)
                         and route(str(node.get("@id") or "").split("#", 1)[0]) == (path, {})
                         and str(node.get("@id") or "").endswith("#entity")]
                if len(nodes) != 1:
                    add("blocker", "missing-typed-profile-entity", iso, kind, ident, target=path)
                elif kind == "organizations":
                    scope = entry.get("scope")
                    node = nodes[0]
                    region = entry.get("region") or entry.get("state")
                    region_label = country_regions.get(iso, {}).get(str(region), region)
                    area = node.get("areaServed")
                    nation = {"@type": "Country", "name": country_name(c)}
                    want = (nation if scope == "national" else
                            {"@type": "AdministrativeArea", "name": region_label, "containedInPlace": nation}
                            if scope in {"regional", "statewide"} and region_label else None)
                    if area != want:
                        add("blocker", "invalid-published-service-scope", iso, kind, ident, "scope")
                    elif want is not None:
                        summary["organizationScopesMatched"] += 1
                    if scope in {"regional", "statewide"} and not region_label:
                        add("review", "regional-scope-without-region", iso, kind, ident, "scope")
                    location = node.get("location")
                    if location and (not isinstance(location, dict) or location.get("containedInPlace") != nation):
                        add("blocker", "published-location-country-mismatch", iso, kind, ident, "country")
        else:
            exclusions["activity-without-worldwide-organization-page" if entry.get("entityClass") == "activity" else
                       "review-only-organization-without-public-profile"] += 1
        if iso == "at":
            legacy = f"{CATALOG[kind][1]}/{ident}.html"
            preferred = route(austria_canonical(kind, entry))[0]
            page_canonical(legacy, preferred, iso, kind, ident)
            inventory["legacyProfileRoutes"] += 1
            if preferred != legacy:
                if legacy in sitemap_routes:
                    add("blocker", "compatibility-route-in-sitemap", iso, kind, ident, target=legacy)
                if preferred not in sitemap_routes:
                    add("blocker", "compatibility-canonical-absent-from-sitemap", iso, kind, ident, target=preferred)

        if kind == "organizations":
            parent = entry.get("parentOrganizationId")
            if parent:
                verify_relation(iso, kind, ident, "parentOrganizationId", "organizations", parent)
                if isinstance(parent, str):
                    parent_edges[iso, ident] = (iso, parent)
            operator = entry.get("operatedBy")
            if isinstance(operator, str):
                verify_relation(iso, kind, ident, "operatedBy", "organizations", operator)
            elif isinstance(operator, dict):
                relation_kinds["external-operator"] += 1
                if not (operator.get("name") and operator.get("url")):
                    add("review", "external-operator-missing-name-or-source", iso, kind, ident, "operatedBy")
            for affiliation in as_list(entry.get("affiliations")):
                if not isinstance(affiliation, dict):
                    add("review", "malformed-affiliation", iso, kind, ident)
                elif affiliation.get("organizationId"):
                    verify_relation(iso, kind, ident, "affiliations", "organizations", affiliation["organizationId"])
                elif affiliation.get("organization"):
                    relation_kinds["external-named-affiliation"] += 1
            for field in ("educationIds", "childPrograms"):
                for target in as_list(entry.get(field)):
                    verify_relation(iso, kind, ident, field, "education", target)
                    back = entities.get((iso, "education", target), {}) if isinstance(target, str) else {}
                    owner = back.get("operatorId") or back.get("parentOrganizationId")
                    if owner and owner != ident:
                        add("review", "education-program-owner-disagrees", iso, kind, ident, field, target)
            doc = source_docs[iso, "organizations"]
            # In Austria these IDs use the dedicated umbrella/network registry, not the organization ID namespace.
            for field, list_name, id_field in (("memberships", "umbrellaOrganizations", "umbrellaId"),
                                                ("regionalNetworks", "regionalNetworks", "networkId")):
                declared = {x.get("id") for x in rows(doc, list_name) if isinstance(x, dict)}
                for edge in as_list(entry.get(field)):
                    if not isinstance(edge, dict):
                        add("review", "malformed-registry-relation", iso, kind, ident, field)
                        continue
                    rid = edge.get(id_field)
                    if rid in declared:
                        relation_kinds["local-registry-"+field] += 1
                    elif isinstance(rid, str) and (iso, "organizations", rid) in entities:
                        verify_relation(iso, kind, ident, field, "organizations", rid)
                    elif edge.get("url") or edge.get("sourceUrl") or edge.get("name") or edge.get("umbrellaName") or edge.get("networkName"):
                        relation_kinds["external-"+field] += 1
                    elif rid:
                        add("review", "unresolved-umbrella-or-network", iso, kind, ident, field,
                            rid if isinstance(rid, str) and ID.fullmatch(rid) else None)
            if can_find_org(entry, c) and label:
                index_item(iso, kind, ident, path, label)
                if city:
                    cities[iso][norm(city)] = city
                for a in as_list(entry.get("activities")):
                    if a:
                        activities[iso][norm(a)] = str(a)
            else:
                exclusions["organization-excluded-from-autocomplete"] += 1

        if kind == "education":
            for key in ("operatorId", "parentOrganizationId"):
                if entry.get(key):
                    verify_relation(iso, kind, ident, key, "organizations", entry[key])
            if entry.get("operatorId") and entry.get("parentOrganizationId") and entry["operatorId"] != entry["parentOrganizationId"]:
                add("review", "provider-and-parent-differ", iso, kind, ident)
            if public_education(entry, ready) and label:
                index_item(iso, kind, ident, path, label)
                if city:
                    cities[iso][norm(city)] = city
            else:
                exclusions["education-without-publication-evidence"] += 1

        if kind == "events":
            org = entry.get("organizerId") or entry.get("organizationId")
            if entry.get("organizerId") and entry.get("organizationId") and entry["organizerId"] != entry["organizationId"]:
                add("blocker", "event-organizer-fields-disagree", iso, kind, ident)
            if org:
                verify_relation(iso, kind, ident, "event-organizer", "organizations", org)
            elif entry.get("organizer"):
                relation_kinds["named-unlinked-organizer"] += 1
            start = entry.get("startDate") or entry.get("date")
            if not archived and upcoming(start, entry.get("endDate"), now=as_of):
                if ready and label:
                    index_item(iso, kind, ident, path, label, start=start)
                    if city:
                        cities[iso][norm(city)] = city
                    for a in as_list(entry.get("categories")):
                        if a:
                            activities[iso][norm(a)] = str(a)
                else:
                    exclusions["upcoming-event-held-out-of-global-by-country-scope"] += 1
                    add("scope", "upcoming-event-excluded-by-country-status", iso, kind, ident)
            else:
                exclusions["past-or-archived-event-outside-global-autocomplete"] += 1

    parent_cycles = set()
    for source in parent_edges:
        visited = {}
        node = source
        while node in parent_edges:
            if node in visited:
                parent_cycles.add(tuple(sorted(x for x, depth in visited.items() if depth >= visited[node])))
                break
            visited[node] = len(visited)
            node = parent_edges[node]
    for cycle in sorted(parent_cycles):
        iso, ident = cycle[0]
        if len(cycle) > 1:
            add("blocker", "parent-organization-cycle", iso, "organizations", ident, "parentOrganizationId")

    for iso in countries:
        for ident, label in cities[iso].items():
            index_item(iso, "city", ident, f"countries/{iso}/", label, {"city": [label]})
        for ident, label in activities[iso].items():
            index_item(iso, "activity", ident, f"countries/{iso}/", label, {"q": [label]})

    index_rows = as_list(search.get("items"))
    if search.get("count") != len(index_rows):
        add("blocker", "autocomplete-count-mismatch")
    for item in index_rows:
        if not isinstance(item, dict):
            add("blocker", "malformed-autocomplete-row")
            continue
        iso, ident = item.get("country"), item.get("id")
        kind = key_for_index(item)
        if not isinstance(iso, str) or iso not in countries or not isinstance(ident, str) or not ident or kind is None:
            add("blocker", "unrecognized-autocomplete-row")
            continue
        key = (iso, kind, ident)
        if key in actual_index:
            add("blocker", "duplicate-typed-autocomplete-key", iso, kind, ident)
        actual_index[key] = item
        expected = expected_index.get(key)
        if expected is None:
            if kind == "events" and key in entities and key not in archives and countries[iso].get("researchStatus") in READY:
                # A recorded index can outlive an event between runs; dates in the index still trigger client-side expiry.
                add("review", "autocomplete-event-awaits-refresh", iso, kind, ident)
            elif kind in {"city", "activity"}:
                add("review", "autocomplete-term-has-no-eligible-contributor", iso, kind, ident)
            else:
                add("blocker", "autocomplete-target-not-eligible", iso, kind, ident)
            continue
        path, query, label, start = expected
        if route(item.get("href")) != (path, query):
            add("blocker", "autocomplete-href-mismatch", iso, kind, ident, target=path)
        if item.get("label") != label or (start is not None and item.get("startDate") != start):
            add("blocker", "autocomplete-label-or-date-mismatch", iso, kind, ident)
        if item.get("countryLabel") != country_name(countries[iso]):
            add("blocker", "autocomplete-country-label-mismatch", iso, kind, ident)
        if kind == "country" and (item.get("researchStatus") != countries[iso].get("researchStatus") or
                                  item.get("ready") is not (countries[iso].get("researchStatus") in READY)):
            add("blocker", "autocomplete-country-scope-mismatch", iso, kind, ident)
        if not isinstance(item.get("search"), str) or not item["search"].strip():
            add("blocker", "autocomplete-empty-search-terms", iso, kind, ident)
    for iso, kind, ident in sorted(expected_index.keys() - actual_index.keys()):
        counterpart = "organizations" if kind == "education" else "education"
        code = ("autocomplete-typed-id-collision" if kind in {"education", "organizations"} and
                (iso, counterpart, ident) in actual_index else "missing-eligible-autocomplete-row")
        add("blocker", code, iso, kind, ident)

    calendar_rows = as_list(calendar.get("events"))
    if calendar.get("count") != len(calendar_rows):
        add("blocker", "global-calendar-count-mismatch")
    seen_calendar = set()
    for item in calendar_rows:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("country", "id")):
            add("blocker", "malformed-global-calendar-row")
            continue
        iso, ident = item["country"], item["id"]
        key = (iso, "events", ident)
        if key in seen_calendar:
            add("blocker", "duplicate-global-calendar-event", iso, "events", ident)
        seen_calendar.add(key)
        entry = entities.get(key)
        if not entry or key in archives or countries.get(iso, {}).get("researchStatus") not in READY:
            add("blocker", "global-calendar-target-not-eligible", iso, "events", ident)
            continue
        wanted = canonical_route("events", iso, ident)
        if (route(item.get("href")) != (wanted, {}) or item.get("startDate") != (entry.get("startDate") or entry.get("date"))
                or item.get("endDate") != entry.get("endDate") or
                item.get("organizerId") != (entry.get("organizerId") or entry.get("organizationId")) or
                item.get("name") != (entry.get("name") or entry.get("title"))):
            add("blocker", "global-calendar-event-projection-mismatch", iso, "events", ident, target=wanted)
    for iso, kind, ident in sorted(expected_index.keys() - seen_calendar):
        if kind == "events":
            add("blocker", "missing-eligible-global-calendar-event", iso, kind, ident)

    organization_links = enc.get("organizations") if isinstance(enc.get("organizations"), dict) else {}
    for key, wiki in organization_links.items():
        parts = key.split("/")
        if len(parts) != 2 or not isinstance(wiki, dict):
            add("blocker", "invalid-encyclopedia-typed-reference")
            continue
        iso, ident = parts
        kind = "education" if wiki.get("profileKind") == "education" else "organizations"
        inventory["encyclopediaProfileReferences"] += 1
        known = entities.get((iso, kind, ident))
        if not known or kind == "organizations" and not is_public_org(known):
            add("blocker", "encyclopedia-reference-has-no-typed-public-target", iso, kind, ident)
    for row in as_list(enc.get("people")):
        if not isinstance(row, dict):
            continue
        for key in as_list(row.get("organizationKeys")):
            inventory["encyclopediaPersonRelations"] += 1
            if not isinstance(key, str) or key not in organization_links:
                add("blocker", "encyclopedia-person-organization-reference-missing", kind="person", item=row.get("id"))
        for iso in as_list(row.get("countries")):
            if not isinstance(iso, str) or iso not in countries:
                add("blocker", "encyclopedia-person-country-reference-missing", kind="person", item=row.get("id"))

    # Undated announcements belong to a candidate feed, not to the public verified event graph.
    for row in as_list(source_feed.get("programCandidates")):
        if not isinstance(row, dict):
            continue
        iso, ident = row.get("country") or "at", row.get("id")
        if isinstance(iso, str) and isinstance(ident, str) and (iso, "events", ident) in seen_calendar:
            add("blocker", "candidate-program-published-as-dated-event", iso, "events", ident)
        else:
            exclusions["undated-member-program-not-in-verified-calendar"] += 1

    for iso, group in event_aliases.items():
        if iso not in countries or not isinstance(group, dict):
            add("blocker", "invalid-event-alias-country")
            continue
        for old, rule in group.items():
            if not isinstance(rule, dict) or not isinstance(old, str) or not ID.fullmatch(old):
                add("blocker", "invalid-event-alias-rule", iso, "event-alias")
                continue
            new = rule.get("id")
            target = entities.get((iso, "events", new)) if isinstance(new, str) else None
            if not target or old == new or (iso, "events", old) in entities:
                add("blocker", "ambiguous-event-alias-target", iso, "event-alias", old)
                continue
            inventory["eventAliasRules"] += 1
            disclosed = {"organizationId": target.get("organizationId") or target.get("organizerId"), **target}
            disclosed["organizationId"] = target.get("organizationId") or target.get("organizerId")
            if any(rule.get(k) != disclosed.get(k) for k in ("startDate", "sourceUrl", "city", "organizationId")):
                add("blocker", "event-alias-identity-evidence-conflict", iso, "event-alias", old)
            destinations = [canonical_route("events", iso, old)]
            if iso == "at":
                destinations.append(f"esemenyek/{old}.html")
            for path in destinations:
                inventory["eventAliasRoutes"] += 1
                inspect_alias_page(path, canonical_route("events", iso, new), iso, old)
                if path in sitemap_routes:
                    add("blocker", "event-alias-route-in-sitemap", iso, "event-alias", old, target=path)

    return {
        "schemaVersion": 1,
        "asOf": as_of.isoformat(),
        "scope": "Offline typed-link, publication-scope and canonical-identity audit; no external claim verification.",
        "summary": {
            **summary, "inventory": dict(inventory), "intentionalExclusions": dict(exclusions),
            "expectedSearchByType": dict(Counter(key[1] for key in expected_index)),
            "actualSearchByType": dict(Counter(key[1] for key in actual_index)),
            "relationCounts": dict(relation_kinds), "calendarProjection": len(seen_calendar),
            "blockers": sum(f["severity"] == "blocker" for f in findings),
            "reviewFindings": sum(f["severity"] == "review" for f in findings),
            "scopeFindings": sum(f["severity"] == "scope" for f in findings),
        },
        "relationsByCountry": {iso: dict(counts) for iso, counts in sorted(related.items())},
        "findings": sorted(findings, key=lambda x: (x["severity"], x["code"], x.get("country", ""),
                                                   x.get("kind", ""), x.get("id", ""), x.get("field", ""))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--as-of", help="ISO date or datetime; defaults to generated calendar time.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report-only", action="store_true", help="Record findings without failing the process.")
    args = parser.parse_args()
    as_of = instant(args.as_of) if args.as_of else None
    if args.as_of and as_of is None:
        parser.error("--as-of is not a valid ISO date or datetime")
    result = audit(args.root, as_of=as_of)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, sort_keys=True))
    return 0 if args.report_only or not result["summary"]["blockers"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Verify the document-layer contract for every public DORAPP profile."""
import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

BASE = "https://www.diaszporaterkep.hu"
ROOT = Path(__file__).resolve().parents[1]
LAYERS = {
    "szervezetek": "legacy_organizations", "oktatas": "legacy_education", "esemenyek": "legacy_events",
    "organizations": "global_organizations", "education": "global_education", "events": "global_events",
}


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = ""
        self.h1 = 0
        self.title = ""
        self.in_title = False
        self.canonicals = []
        self.description = ""
        self.images = []
        self.links = []
        self.anchor = None
        self.external_resource = []
        self.schema = []
        self.json_in_progress = None

    def handle_starttag(self, tag, pairs):
        a = dict(pairs)
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "title":
            self.in_title = True
        if tag == "h1":
            self.h1 += 1
        if tag == "meta" and a.get("name") == "description":
            self.description = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a.get("href"))
        if tag == "img":
            self.images.append((a, self.anchor))
        if tag == "a":
            self.links.append(a.get("href"))
            self.anchor = {"text": a.get("aria-label") or ""}
        if tag == "script" and a.get("type") == "application/ld+json":
            self.json_in_progress = ""
        if tag in {"img", "iframe", "script", "video", "audio", "source"}:
            src = a.get("src") or ""
            hostname = urlsplit(src).hostname
            if hostname and hostname != "www.diaszporaterkep.hu":
                self.external_resource.append(tag)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.anchor is not None:
            self.anchor["text"] += data
        if self.json_in_progress is not None:
            self.json_in_progress += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "a":
            self.anchor = None
        if tag == "script" and self.json_in_progress is not None:
            self.schema.append(self.json_in_progress)
            self.json_in_progress = None


def audit(root):
    root = Path(root)
    sitemap = {(BASE, unquote(urlsplit(e.text).path)) for e in ElementTree.parse(root / "sitemap.xml").getroot().findall(
        "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
    ) if e.text and urlsplit(e.text).netloc == "www.diaszporaterkep.hu"}
    counts = Counter()
    fields = Counter()
    dup_titles = Counter()
    errors = []

    for path in sorted(root.rglob("*.html")):
        path_parts = path.relative_to(root).parts
        if not (len(path_parts) == 2 or (len(path_parts) == 4 and path_parts[0] == "countries")) or path.parent.name not in LAYERS:
            continue
        if path.name == "index.html":
            continue
        counts[LAYERS[path.parent.name]] += 1
        p = Profile()
        p.feed(path.read_text(encoding="utf-8"))
        route = "/" + "/".join(path_parts)
        def fail(reason):
            errors.append(f"{route}: {reason}")
        if p.lang not in {"hu", "hu-AT"} or p.h1 != 1 or not p.title.strip() or not p.description.strip():
            fail("missing title, description, H1 or page language")
        dup_titles[p.title.strip()] += 1
        if (len(p.canonicals) != 1 or not p.canonicals[0]
                or urlsplit(p.canonicals[0]).netloc != "www.diaszporaterkep.hu"):
            fail("canonical must exist once on the production domain")
            continue
        canonical = p.canonicals[0]
        canonical_path = unquote(urlsplit(canonical).path)
        if not (root / canonical_path.lstrip("/")).is_file():
            fail("canonical destination is not a generated profile")
        if route != canonical_path:
            fields["compatibility_aliases"] += 1
            if (BASE, route) in sitemap:
                fail("compatibility URL appears in the sitemap")
            if (BASE, canonical_path) not in sitemap:
                fail("preferred Austria profile missing from the sitemap")
        if "/impresszum.html#adatvedelem" not in p.links:
            fail("no static privacy link")
        if p.external_resource:
            fail("external resources embedded directly in static HTML")
        for img, anchor in p.images:
            fields["image_tags"] += 1
            if "alt" not in img:
                fail("image has no alt attribute")
            elif not img["alt"]:
                fields["decorative_images"] += 1
                wiki_badge = img.get("src") == "/assets/wikipedia-w.svg" and anchor and "wikipédia" in anchor["text"].casefold()
                if not wiki_badge and img.get("aria-hidden") != "true" and img.get("role") != "presentation":
                    fail("empty alt without an explicit decorative treatment")
        try:
            nodes = json.loads(p.schema[0])["@graph"]
            if not any(n.get("@id") == canonical + "#page" for n in nodes):
                fail("structured page ID differs from canonical")
            if not any(n.get("@id") == BASE + "/#publisher" for n in nodes):
                fail("structured publisher ID differs from the canonical publisher")
            if not any(n.get("@type") == "BreadcrumbList" for n in nodes):
                fail("missing breadcrumb schema")
        except (IndexError, TypeError, KeyError, json.JSONDecodeError):
            fail("missing or invalid structured-data graph")

    return {
        "profile_html_files": sum(counts.values()), "by_layer": dict(counts),
        **dict(fields),
        "repeated_title_groups": sum(1 for n in dup_titles.values() if n > 1),
        "error_count": len(errors), "errors": errors,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--report", type=Path, help="Optional full JSON report, separate from published data.")
    args = cli.parse_args()
    result = audit(args.root)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "errors"}, ensure_ascii=False))
    for error in result["errors"][:20]:
        print(error)
    raise SystemExit(1 if result["error_count"] else 0)

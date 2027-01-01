#!/usr/bin/env python3
import json
from pathlib import Path
from xml.sax.saxutils import escape
from urllib.parse import quote
from encyclopedia import load_registry
from profile_evidence import austria_canonical

from public_education import public_education
from validate_civic_records import has_civic_documentation

ROOT=Path(__file__).resolve().parents[1]
BASE="https://www.diaszporaterkep.hu"
READY={"reviewed","verified-zero"}

org=json.loads((ROOT/"data/organizations.json").read_text(encoding="utf-8"))
edu=json.loads((ROOT/"data/education.json").read_text(encoding="utf-8"))
ev=json.loads((ROOT/"data/events.json").read_text(encoding="utf-8"))
globaldb=json.loads((ROOT/"data/global.json").read_text(encoding="utf-8"))

org_updated=str(org.get("updated") or "")[:10]
edu_updated=str(edu.get("updated") or "")[:10]
event_updated=str(ev.get("updated") or "")[:10]
global_updated=max(x for x in (org_updated,edu_updated,event_updated) if x)

urls=[
    (f"{BASE}/",global_updated),
    # Static legal and methodology pages do not change with the event feed.
    (f"{BASE}/forrasok.html",""),
    (f"{BASE}/fejlesztesi-terv.html",""),
    (f"{BASE}/open-data/",""),
    (f"{BASE}/impresszum.html",""),
    (f"{BASE}/adatminoseg.html",global_updated),
]
# Advertise the actual preferred leaves once; keep legacy-only activities.
urls += [(u, str(x.get("profileVerifiedAt") or org_updated)[:10])
         for x in org.get("organizations", [])
         if "/szervezetek/" in (u := austria_canonical("organizations", x))]
urls += [(f"{BASE}/tartomanyok/{x['id']}.html",org_updated) for x in org.get("states",[])]
urls += [(f"{BASE}/kategoriak/{x['id']}.html",org_updated) for x in org.get("categoryDefinitions",[])]

for c in globaldb.get("countries",[]):
    reviewed=c.get("researchStatus") in READY
    iso=c["iso2"]
    if reviewed:
        urls.append((f"{BASE}/countries/{iso}/",global_updated))

    op=ROOT/"data"/"countries"/iso/"organizations.json"
    if op.exists():
        try: odoc=json.loads(op.read_text(encoding="utf-8"))
        except Exception: odoc={}
        for o in odoc.get("organizations",odoc.get("items",[])):
            if o.get("entityClass")=="activity" or o.get("status") in {"candidate","unverified","needs-review","needs_review"}:
                continue
            supported=bool(o.get("profileVerifiedAt") and any(
                isinstance(e,dict) and e.get("url") and e.get("type") in {"official","government","institutional","registry"}
                for e in (o.get("evidenceSources") or [])
            ))
            if o.get("id") and (reviewed or supported or has_civic_documentation(o)):
                urls.append((f"{BASE}/countries/{iso}/organizations/{quote(str(o['id']))}.html",str(o.get("profileVerifiedAt") or global_updated)[:10]))

    ep=ROOT/"data"/"countries"/iso/"education.json"
    if ep.exists():
        try: edoc=json.loads(ep.read_text(encoding="utf-8"))
        except Exception: edoc={}
        for e in edoc.get("institutions",edoc.get("education",edoc.get("items",[]))):
            if public_education(e, reviewed):
                urls.append((f"{BASE}/countries/{iso}/education/{quote(str(e['id']))}.html",str(e.get("verifiedAt") or global_updated)[:10]))

    if not reviewed:
        continue

    vp=ROOT/"data"/"countries"/iso/"events.json"
    if vp.exists():
        try: vdoc=json.loads(vp.read_text(encoding="utf-8"))
        except Exception: vdoc={}
        for e in [*vdoc.get("events",vdoc.get("items",[])), *vdoc.get("archive",[])]:
            if e.get("id"):
                urls.append((f"{BASE}/countries/{iso}/events/{quote(str(e['id']))}.html",str(e.get("verifiedAt") or global_updated)[:10]))

wiki=load_registry()
wiki_dates=[r["verifiedOn"] for r in [*wiki["organizations"].values(), *wiki["people"]]]
urls.append((f"{BASE}/wikipedia/",max(wiki_dates,default="")))

seen=set()
dedup=[]
for item in urls:
    if item[0] in seen: continue
    seen.add(item[0]); dedup.append(item)

xml=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for u,lastmod in dedup:
    extra=f"<lastmod>{escape(lastmod)}</lastmod>" if lastmod else ""
    xml.append(f"  <url><loc>{escape(u)}</loc>{extra}</url>")
xml.append("</urlset>")
(ROOT/"sitemap.xml").write_text("\n".join(xml)+"\n",encoding="utf-8")
print(f"sitemap_urls={len(dedup)}")

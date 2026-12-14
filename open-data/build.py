# SPDX-License-Identifier: MIT
"""Compile an explicitly selected, facts-only DÖR export without fetching data."""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BASE = "https://www.diaszporaterkep.hu"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
FIELDS = ("id", "name", "city", "region", "sourceUrl")
REGIONS = {"Burgenland", "Kärnten", "Niederösterreich", "Oberösterreich", "Salzburg",
           "Steiermark", "Tirol", "Vorarlberg", "Wien"}


def export(source, known_ids):
    if set(source) != {"releasedOn", "organizations"}:
        raise ValueError("Unexpected export input fields")
    stamp = source["releasedOn"]
    if date.fromisoformat(stamp).isoformat() != stamp:
        raise ValueError("Release date must use YYYY-MM-DD")
    rows = []
    used = set()
    for entry in source["organizations"]:
        if set(entry) != set(FIELDS):
            raise ValueError("Only whitelisted fields are allowed")
        ident = entry["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", ident) or ident in used or ident not in known_ids:
            raise ValueError("Unexpected, duplicate or unrecognized public identifier")
        for field in ("name", "city", "region"):
            value = entry[field]
            if not isinstance(value, str) or not re.fullmatch(r"[\w][\w .–’'/()-]{0,149}", value):
                raise ValueError("Invalid public organization name or geography")
        if entry["region"] not in REGIONS:
            raise ValueError("Unknown Austrian federal state")
        link = urlsplit(entry["sourceUrl"])
        if (link.scheme != "https" or not link.hostname or link.username or link.password
                or link.query or link.fragment or not re.fullmatch(r"https://[a-zA-Z0-9./%-]+", entry["sourceUrl"])):
            raise ValueError("Only public HTTPS source links without parameters are allowed")
        used.add(ident)
        rows.append({"id": ident, "country": "AT", **{k: entry[k] for k in FIELDS[1:]},
                     "profileUrl": f"{BASE}/countries/at/organizations/{ident}.html"})
    rows.sort(key=lambda r: r["id"])
    data = {"schemaVersion":"1.0", "country":"AT", "scope":"curated-pilot",
            "releasedOn":stamp, "attribution":"DÖR – Diaszpóra Térkép",
            "license":LICENSE, "datasetUrl":f"{BASE}/open-data/", "organizations":rows}
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=("id", "country", "name", "city", "region",
                                              "sourceUrl", "profileUrl", "releasedOn", "license", "attribution"),
                            lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "releasedOn":stamp, "license":LICENSE, "attribution":data["attribution"]})
    return {"austria-organizations.json": json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            "austria-organizations.csv": buffer.getvalue()}


def build(check=False):
    source = json.loads((ROOT / "austria-pilot-source.json").read_text(encoding="utf-8"))
    canonical = json.loads((ROOT.parent / "data/organizations.json").read_text(encoding="utf-8"))
    known = {row["id"] for row in canonical["organizations"]
             if row.get("entityClass") == "organization" and row.get("status") not in
             {"candidate", "unverified", "needs-review", "needs_review"}}
    for name, result in export(source, known).items():
        target = ROOT / "v1" / name
        if check:
            if not target.is_file() or target.read_bytes() != result.encode():
                raise SystemExit(f"Out of date: {name}")
        else:
            target.write_bytes(result.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    build(parser.parse_args().check)

#!/usr/bin/env python3
"""Notify IndexNow of changed canonical pages from a successful Pages release."""
import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

BASE = "https://www.diaszporaterkep.hu"
HOST = "www.diaszporaterkep.hu"
KEY = "9f12a6c4d78b4e2fa3c1b6590d7e8a42"
ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def changed_files(root, ref, base=None):
    # Prefer the last published Pages revision. Fall back to the first parent.
    # NUL delimiters
    # preserve literal Hungarian file names instead of Git's escaped display.
    data = subprocess.check_output(
        ["git","diff","--name-only","--diff-filter=AMR","-z",base or ref+"^1",ref,"--"],
        cwd=root,
    )
    return data.decode("utf-8").split("\0")


def to_url(path):
    if not path.endswith(".html") or path.startswith("/") or ".." in path.split("/"):
        return None
    if path == "index.html" or path.endswith("/index.html"):
        path = path.removesuffix("index.html")
    return BASE + "/" + quote(path, safe="/")


def submission_urls(root, files):
    sitemap = ElementTree.parse(root / "sitemap.xml")
    urls = {e.text for e in sitemap.findall(f"./{NS}url/{NS}loc") if e.text and urlsplit(e.text).netloc == HOST}
    # Being in the release sitemap is necessary: no mirrored/redirect URLs,
    # technical JSON, noindex research pages, or deleted files.
    return list(dict.fromkeys(url for p in files if (url := to_url(p)) in urls and (root / p).is_file()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref",default="HEAD")
    parser.add_argument("--base")
    parser.add_argument("--dry-run",action="store_true")
    args = parser.parse_args()
    urls = submission_urls(ROOT,changed_files(ROOT,args.ref,args.base))
    if args.dry_run or not urls:
        print(json.dumps({"mode":"dry-run" if args.dry_run else "no-change","count":len(urls),"urls":urls},ensure_ascii=False))
        return
    for i in range(0,len(urls),10000):
        batch=urls[i:i+10000]
        payload=json.dumps({"host":HOST,"key":KEY,"keyLocation":f"{BASE}/{KEY}.txt","urlList":batch}).encode()
        request=Request("https://api.indexnow.org/indexnow",data=payload,headers={"Content-Type":"application/json; charset=utf-8","User-Agent":"DORAPP-IndexNow/2.0"},method="POST")
        with urlopen(request,timeout=20) as response:
            print("IndexNow accepted:",response.status,"URLs:",len(batch))


if __name__ == "__main__":
    main()

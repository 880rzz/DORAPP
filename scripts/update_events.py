#!/usr/bin/env python3
from __future__ import annotations
from urllib.parse import urldefrag, urlsplit
import json,re,time,urllib.request,urllib.parse,threading
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from html import unescape
from html.parser import HTMLParser
from email.utils import parsedate_to_datetime
from event_time import upcoming, archived
from event_aliases import normalize_event_alias

ROOT=Path(__file__).resolve().parents[1]
ORG_FILE=ROOT/"data/organizations.json"
EVENT_FILE=ROOT/"data/events.json"
HEALTH_FILE=ROOT/"data/source-health.json"
UA="Mozilla/5.0 (compatible; DORAPP-AustriaHungarianPrograms/1.4; +https://github.com/880rzz/DORAPP)"
HOST_MIN_INTERVAL=1.5
MAX_EVENT_DETAIL_PAGES=12
_HOST_GUARD=threading.Lock()
_HOST_LOCKS={}
_HOST_LAST={}

def host_lock(url:str):
    host=urllib.parse.urlsplit(url).netloc.lower()
    with _HOST_GUARD:
        lock=_HOST_LOCKS.setdefault(host,threading.Lock())
    return host,lock

PROGRAM_CATEGORY_DEFINITIONS=[
    {"id":"gyermek","label":"Gyermekprogram"},
    {"id":"zene","label":"Zene"},
    {"id":"szinhaz","label":"Színház / előadás"},
    {"id":"irodalom","label":"Irodalom"},
    {"id":"cserkesz","label":"Cserkészet"},
    {"id":"kirandulas","label":"Kirándulás"},
    {"id":"workshop","label":"Workshop / képzés"},
    {"id":"diak","label":"Diákprogram"},
    {"id":"megemlekezes","label":"Megemlékezés"},
    {"id":"kozosseg","label":"Közösségi program"}
]
EVENT_HINT=re.compile(r"(event|events|event-details|veranstaltung|termine|program|programme|esemeny|rendezveny|calendar)",re.I)

def retry_delay(header, now=None):
    if not header:
        return 0
    if header.isascii() and header.isdecimal():
        return int(header)
    try:
        retry_at = parsedate_to_datetime(header)
        if retry_at is None or retry_at.tzinfo is None:
            return 0
        return max(0, (retry_at - (now or datetime.now(timezone.utc))).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 0


def fetch(url:str)->tuple[str,str]:
    last=None
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/xhtml+xml,text/calendar,application/json;q=0.9,*/*;q=0.8","Accept-Language":"hu,en;q=0.8,de;q=0.7"})
            host,lock=host_lock(url)
            with lock:
                delay=HOST_MIN_INTERVAL-(time.monotonic()-_HOST_LAST.get(host,0.0))
                if delay>0:
                    time.sleep(delay)
                try:
                    with urllib.request.urlopen(req,timeout=12) as r:
                        raw=r.read(3_000_000)
                        ct=r.headers.get_content_type()
                        return raw.decode(r.headers.get_content_charset() or "utf-8","replace"),ct
                finally:
                    _HOST_LAST[host]=time.monotonic()
        except Exception as ex:
            last=ex
            code=getattr(ex,"code",None)
            transient_http=code in (429,500,502,503,504)
            transient_network=code is None
            should_retry=(transient_http and attempt<2) or (transient_network and attempt<1)
            if should_retry:
                headers=getattr(ex,"headers",None)
                retry_after=retry_delay(headers.get("Retry-After") if headers else None)
                if retry_after > 30:
                    # Defer this request rather than retrying before the source permits it.
                    raise
                fallback=5.0*(attempt+1) if code==429 else 2.0*(attempt+1)
                time.sleep(max(fallback,retry_after))
                continue
            raise
    raise last

def jsonld_blocks(html:str):
    for b in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',html,re.I|re.S):
        try: yield json.loads(unescape(b).strip())
        except Exception: continue

def walk(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values(): yield from walk(v)
    elif isinstance(obj,list):
        for v in obj: yield from walk(v)

def is_event(x):
    t=x.get("@type")
    return t=="Event" or (isinstance(t,list) and "Event" in t)

def location_country(location):
    if not isinstance(location,dict):
        return ""
    address=location.get("address")
    if not isinstance(address,dict):
        return ""
    country=address.get("addressCountry")
    if isinstance(country,dict):
        country=country.get("name") or country.get("@id") or ""
    return clean_text(country).casefold()


def addr_text(location):
    if not isinstance(location,dict): return None,None
    venue=location.get("name"); a=location.get("address")
    if isinstance(a,str): return venue,a
    if isinstance(a,dict):
        bits=[a.get("streetAddress"),a.get("postalCode"),a.get("addressLocality"),a.get("addressRegion"),a.get("addressCountry")]
        return venue,", ".join(str(x) for x in bits if x)
    return venue,None

def slug(s): return re.sub(r"[^a-z0-9áéíóöőúüű]+","-",str(s).lower()).strip("-")
def event_id(org_id,name,start): return f"{org_id}-{slug(name)}-{slug(start)}"[:180]

def normalize_iso_datetime(value):
    """Canonicalize loose Schema.org dates before they reach public JSON."""
    s=str(value or "").strip()
    m=re.fullmatch(
        r"(\d{4})-(\d{1,2})-(\d{1,2})(?:T(\d{1,2}):(\d{2})(?::(\d{2})(\.\d+)?)?(Z|[+-]\d{1,2}:\d{2})?)?",
        s,
    )
    if not m:
        return s
    year,month,day,hour,minute,second,fraction,offset=m.groups()
    result=f"{year}-{int(month):02d}-{int(day):02d}"
    if hour is None:
        return result
    result+=f"T{int(hour):02d}:{minute}"
    if second is not None:
        result+=f":{second}{fraction or ''}"
    if offset:
        if offset!="Z":
            sign=offset[0]
            offset_hour,offset_minute=offset[1:].split(":",1)
            offset=f"{sign}{int(offset_hour):02d}:{offset_minute}"
            if offset in {"+01:00","+02:00"}:
                try:
                    local_dt=datetime.fromisoformat(result).replace(tzinfo=ZoneInfo("Europe/Vienna"))
                except ValueError:
                    return s
                expected=local_dt.strftime("%z")
                offset=f"{expected[:3]}:{expected[3:]}"
        result+=offset
    try:
        datetime.fromisoformat(result.replace("Z","+00:00"))
    except ValueError:
        return s
    return result

def text_value(v):
    if isinstance(v,str): return clean_text(v)
    if isinstance(v,dict): return clean_text(v.get("name") or v.get("description") or "")
    return ""

def clean_text(v):
    s=unescape(str(v or ""))
    s=re.sub(r"\\[nN]"," ",s)
    s=s.replace(r"\,",",").replace(r"\;",";").replace(r"\\","\\")
    return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s)).strip()

def offer_details(v):
    offers=v if isinstance(v,list) else ([v] if isinstance(v,dict) else [])
    for o in offers:
        if not isinstance(o,dict): continue
        url=o.get("url")
        price=o.get("price")
        currency=o.get("priceCurrency")
        availability=o.get("availability")
        if url or price is not None or currency or availability:
            return url,price,currency,availability
    return None,None,None,None

def people_names(v):
    vals=v if isinstance(v,list) else ([v] if v else [])
    out=[]
    for p in vals:
        name=text_value(p)
        if name and name not in out: out.append(name)
    return out

def apply_reviewed_source_occurrence(record):
    """Correct only an exact, editor-reviewed source occurrence before deduplication."""
    path = ROOT / "data/event-editorial-details.json"
    overrides = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    def colon_offset(value):
        return re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", str(value or ""))
    for preferred_id, override in overrides.items():
        reviewed = override.get("reviewedSourceOccurrence")
        if not reviewed or record.get("sourceUrl") != override.get("eventSource"):
            continue
        if any(record.get(k) != reviewed.get(k) for k in ("organizationId", "city")) or record.get("name") != reviewed.get("originalName"):
            continue
        if colon_offset(record.get("startDate")) not in {colon_offset(override.get("originalStart")), colon_offset(override.get("startDate"))}:
            continue
        result = {**record, "id": preferred_id, "name": reviewed["name"]}
        for key in ("startDate", "endDate", "venue", "address", "organizer", "description", "city", "state"):
            if key in override:
                result[key] = override[key]
        result["editorialSourceUrl"] = override["editorialSource"]
        return result
    return record


def normalize(x,org,source,discovered_from=None):
    name=str(x.get("name") or "").strip(); start=normalize_iso_datetime(x.get("startDate"))
    if not name or not start: return None
    country=location_country(x.get("location"))
    if country and country not in {"at","aut","austria","österreich","osterreich"}:
        return None
    venue,address=addr_text(x.get("location"))
    registration,price,currency,availability=offer_details(x.get("offers"))
    image=x.get("image")
    if isinstance(image,list): image=image[0] if image else None
    if isinstance(image,dict): image=image.get("url")
    audience=x.get("audience")
    audience_text=text_value(audience)
    return apply_reviewed_source_occurrence({"id":event_id(org["id"],name,start),"organizationId":org["id"],"name":name,"organizer":org["name"],
            "state":org["state"],"city":org["city"],"venue":venue,"address":address,
            "startDate":str(start),"endDate":normalize_iso_datetime(x.get("endDate")),
            "description":clean_text(x.get("description")),
            "eventStatus":text_value(x.get("eventStatus")) or None,
            "attendanceMode":text_value(x.get("eventAttendanceMode")) or None,
            "registrationUrl":registration,
            "price":price,"priceCurrency":currency,"availability":availability,
            "performers":people_names(x.get("performer") or x.get("performers")),
            "audience":audience_text or None,"image":image,
            "sourceUrl":x.get("url") or source,"discoveredFrom":discovered_from or source,
            "verifiedAt":datetime.now(timezone.utc).isoformat()})

def classify_program_categories(e):
    text=" ".join(str(e.get(k) or "") for k in ("name","description","organizer","venue")).casefold()
    org=str(e.get("organizationId") or "").casefold()
    cats=[]
    def add(cat):
        if cat not in cats: cats.append(cat)
    if re.search(r"gyerek|gyermek|mese|játsz|előkészítő|elokeszito|kicsi|ovi|óvoda",text): add("gyermek")
    if re.search(r"zene|jazz|dob|koncert|ének|enek|zenés|zenes|népdal|nepdal",text): add("zene")
    if re.search(r"színház|szinhaz|theater|musical|előadás|eloadas|dráma|drama|monspart",text): add("szinhaz")
    if re.search(r"irodal|író|iro|könyv|konyv|dragomán|dragoman",text): add("irodalom")
    if "cserkesz" in org or re.search(r"cserkész|cserkesz|őrsi|orsi|akadályverseny|akadalyverseny",text): add("cserkesz")
    if re.search(r"kirándul|kirandul|túra|tura",text): add("kirandulas")
    if re.search(r"workshop|műhely|muhely|képzés|kepzes|kurzus|előkészítő|elokeszito",text): add("workshop")
    if re.search(r"gólya|golya|diák|diak|egyetemista|mde",text): add("diak")
    if re.search(r"megemlékez|megemlekez|1956|emlék",text): add("megemlekezes")
    if not cats: add("kozosseg")
    return cats

def canonical_text(v):
    return re.sub(r"[^a-z0-9áéíóöőúüű]+"," ",clean_text(v).casefold()).strip()

def canonical_event_title(v):
    """Ignore source-added availability labels when comparing event identity."""
    title=canonical_text(v)
    title=re.sub(r"^(?:teltház|sold out|ausverkauft)\s+","",title).strip()
    if title=="cserkésztalálkozó":
        return "cserkészfoglalkozás"
    return title

def local_day(start):
    s=str(start or "")
    m=re.match(r"^(\\d{4}-\\d{2}-\\d{2})",s)
    return m.group(1) if m else s[:10]

def event_key(e):
    # Semantic identity: same organizer + normalized title + local calendar day.
    # This intentionally ignores timezone serialization differences (+02:00 vs no offset).
    return (str(e.get("organizationId") or ""), canonical_event_title(e.get("name") or ""), local_day(e.get("startDate")))

def source_event_key(e):
    # The same detail page cannot represent separate events merely because a
    # broad calendar URL is attached to more than one directory record.
    source=str(e.get("sourceUrl") or "").strip().rstrip("/").casefold()
    return (source,canonical_event_title(e.get("name") or ""),local_day(e.get("startDate"))) if source else None

def event_score(e):
    start=str(e.get("startDate") or "")
    tz_bonus=2 if re.search(r"(Z|[+-]\\d{2}:?\\d{2})$",start) else 0
    fields=("venue","address","description","registrationUrl","price","priceCurrency","availability","image","eventStatus","attendanceMode","audience")
    richness=sum(1 for k in fields if e.get(k))
    source_bonus=1 if "/event" in str(e.get("sourceUrl") or "").lower() else 0
    return tz_bonus+richness+source_bonus

def merge_event(a,b):
    primary,secondary=(a,b) if event_score(a)>=event_score(b) else (b,a)
    out=dict(primary)
    for k,v in secondary.items():
        if out.get(k) in (None,"",[],{}) and v not in (None,"",[],{}):
            out[k]=v
    program_categories=[]
    for cat in list(primary.get("programCategories") or [])+list(secondary.get("programCategories") or []):
        if cat and cat not in program_categories:
            program_categories.append(cat)
    if program_categories:
        out["programCategories"]=program_categories
    performers=[]
    for p in list(primary.get("performers") or [])+list(secondary.get("performers") or []):
        p=clean_text(p)
        if p and p.casefold()!="organization" and p not in performers:
            performers.append(p)
    out["performers"]=performers
    for k in ("description","address","venue"):
        if out.get(k):
            out[k]=clean_text(str(out[k]).replace("\\\\n"," ").replace("\\\\, ",", ").replace("\\\\,",","))
    return out

def dedupe_events(items, country=None):
    merged={}
    for e in items:
        e = normalize_event_alias(e, country) if country else e
        k=event_key(e)
        merged[k]=merge_event(merged[k],e) if k in merged else e
    by_source={}
    passthrough=[]
    for e in merged.values():
        k=source_event_key(e)
        if not k:
            passthrough.append(e)
        else:
            by_source[k]=merge_event(by_source[k],e) if k in by_source else e
    return passthrough+list(by_source.values())

def futureish(start, end=None):
    """Compatibility entry point for ingestion code and tests."""
    return upcoming(start, end)


def keep_published_archive(rows, previous):
    """Never let an expired event lose its already published canonical URL."""
    by_id = {e["id"]:e for e in rows}
    for e in previous:
        if e.get("id") and archived(e.get("startDate") or e.get("date"), e.get("endDate")):
            by_id.setdefault(e["id"], e)
    return list(by_id.values())


def partition_events(rows, existing_archive=()):
    """Expose only active records to old consumers, retaining stable IDs separately."""
    active = {}
    archived_rows = {e["id"]:e for e in existing_archive if e.get("id")}
    for e in rows:
        key = e["id"]
        if archived(e.get("startDate") or e.get("date"), e.get("endDate")):
            archived_rows[key] = e
        else:
            active[key] = e
            archived_rows.pop(key, None)
    order = lambda e: (str(e.get("startDate") or e.get("date") or ""), e["id"])
    return sorted(active.values(),key=order), sorted(archived_rows.values(),key=order)


def apply_editorial_event_details(rows):
    path = ROOT/"data/event-editorial-details.json"
    overrides = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for e in rows:
        override = overrides.get(e.get("id"))
        if not override or e.get("sourceUrl") != override["eventSource"]:
            continue
        if override.get("originalStart"):
            # Exact occurrence, not merely the same recurring event or calendar.
            if e.get("startDate") not in {override["originalStart"], override.get("startDate")}:
                continue
            for key in ("venue", "address", "organizer", "startDate", "endDate", "multipleVenues", "price", "priceCurrency", "city", "state"):
                if key in override:
                    e[key] = override[key]
        if "description" in override:
            e["description"] = override["description"]
        e["editorialSourceUrl"] = override["editorialSource"]
    return rows


class DetailLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.base = None
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        href = values.get("href")
        if not href:
            return
        if tag == "base" and self.base is None:
            self.base = href
        elif tag in {"a", "area"} or (tag == "link" and values.get("type") == "text/calendar"):
            self.hrefs.append(href)


DETAIL_RESOURCE = re.compile(r"\.(?:css|js|mjs|png|jpe?g|gif|webp|avif|svg|ico|woff2?|ttf|mp4)(?:$)", re.I)


def links(html,base):
    root = urldefrag(base)[0]
    host = urlsplit(root).netloc.casefold()
    inventory = DetailLinks()
    inventory.feed(html)
    try:
        link_base = urllib.parse.urljoin(root, inventory.base) if inventory.base else root
    except ValueError:
        link_base = root
    out, seen = [], {root}
    for href in inventory.hrefs:
        if href.lstrip().startswith("#"):
            continue
        try:
            url = urldefrag(urllib.parse.urljoin(link_base, href))[0]
            p = urlsplit(url)
        except ValueError:
            continue
        if p.scheme not in ("https", "http") or p.netloc.casefold() != host or url in seen:
            continue
        if DETAIL_RESOURCE.search(p.path):
            continue
        if p.path.lower().endswith(".ics") or EVENT_HINT.search(p.path+"?"+p.query):
            seen.add(url)
            out.append(url)
    return out


def event_detail_priority(url):
    """Use the bounded detail budget for feeds and event pages before listings."""
    parts = urlsplit(url)
    segments = [part.casefold() for part in parts.path.strip("/").split("/") if part]
    if parts.path.casefold().endswith(".ics"):
        return 0
    if "category" in segments or "tag" in segments or "page" in segments:
        return 3
    event_routes = {"event", "events", "event-details", "veranstaltung", "veranstaltungen", "esemeny", "esemenyek"}
    if any(segment in event_routes for segment in segments[:-1]):
        return 1
    return 2


def unfold_ics(text):
    lines=text.replace("\r\n","\n").replace("\r","\n").split("\n"); out=[]
    for line in lines:
        if line[:1] in (" ","\t") and out: out[-1]+=line[1:]
        else: out.append(line)
    return out

def ics_date(v):
    v=v.strip()
    for fmt in ("%Y%m%dT%H%M%SZ","%Y%m%dT%H%M%S","%Y%m%dT%H%M","%Y%m%d"):
        try:
            d=datetime.strptime(v,fmt)
            if fmt=="%Y%m%d": return d.date().isoformat()
            if v.endswith("Z"): return d.replace(tzinfo=timezone.utc).isoformat().replace("+00:00","Z")
            return d.isoformat()
        except ValueError: pass
    return v

def ics_events(text,org,source,discovered_from):
    blocks=re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT",text,re.S|re.I)
    for block in blocks:
        fields={}
        for line in unfold_ics(block):
            if ":" not in line: continue
            k,v=line.split(":",1); fields[k.split(";",1)[0].upper()]=v.strip()
        name=fields.get("SUMMARY"); start=fields.get("DTSTART")
        if not name or not start: continue
        start=ics_date(start); end=ics_date(fields.get("DTEND","")) if fields.get("DTEND") else ""
        address=fields.get("LOCATION") or None
        url=fields.get("URL") or source
        yield {"id":event_id(org["id"],name,start),"organizationId":org["id"],"name":name,"organizer":org["name"],
               "state":org["state"],"city":org["city"],"venue":None,"address":address,
               "startDate":start,"endDate":end,"description":clean_text(fields.get("DESCRIPTION","")),
               "registrationUrl":None,"price":None,"priceCurrency":None,"availability":None,
               "performers":[],"audience":None,"image":None,"eventStatus":None,"attendanceMode":None,
               "sourceUrl":url,"discoveredFrom":discovered_from,
               "verifiedAt":datetime.now(timezone.utc).isoformat()}


HU_MONTHS={
    "január":1,"február":2,"március":3,"április":4,"május":5,"június":6,
    "július":7,"augusztus":8,"szeptember":9,"október":10,"november":11,"december":12
}

def html_cell_text(fragment):
    fragment=re.sub(r"<br\s*/?>"," ",fragment,flags=re.I)
    fragment=re.sub(r"<[^>]+>"," ",fragment)
    return clean_text(unescape(fragment))

def reformatus_table_events(html,org,url,root_source):
    parsed=urllib.parse.urlparse(url)
    if not parsed.netloc.lower().endswith("reformatus.at"):
        return []
    ym=re.search(r"/events/(\d{4})/?",parsed.path,re.I)
    if not ym:
        return []
    year=int(ym.group(1))
    out=[]
    for row_html in re.findall(r"<tr\b[^>]*>(.*?)</tr>",html,re.I|re.S):
        cells=re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>",row_html,re.I|re.S)
        if len(cells)<2:
            continue
        values=[html_cell_text(x) for x in cells]
        dm=re.search(
            r"(január|február|március|április|május|június|július|augusztus|szeptember|október|november|december)"
            r"\s+0?(\d{1,2})\D+?(\d{1,2}):(\d{2})",
            values[0],re.I
        )
        if not dm:
            continue
        month=HU_MONTHS[dm.group(1).lower()]
        day=int(dm.group(2)); hour=int(dm.group(3)); minute=int(dm.group(4))
        start=datetime(year,month,day,hour,minute,tzinfo=ZoneInfo("Europe/Vienna")).isoformat()
        topic=values[1].strip()
        if not topic:
            continue
        short_name=re.split(r"Gyermek-istentiszteleteinkre",topic,1,flags=re.I)[0].strip()
        name=short_name or topic
        address=values[2].strip() if len(values)>2 and values[2].strip() else None
        out.append({
            "id":event_id(org["id"],name,start),
            "organizationId":org["id"],"name":name,"organizer":org["name"],
            "state":org["state"],"city":org["city"],"venue":None,"address":address,
            "startDate":start,"endDate":"","description":topic,
            "registrationUrl":None,"price":None,"priceCurrency":None,"availability":None,
            "performers":[],"audience":None,"image":None,"eventStatus":"https://schema.org/EventScheduled",
            "attendanceMode":"https://schema.org/OfflineEventAttendanceMode",
            "sourceUrl":url,"discoveredFrom":root_source,
            "verifiedAt":datetime.now(timezone.utc).isoformat()
        })
    return out

def collect_page(url,org,root_source):
    body,ct=fetch(url); found=[]
    if ct=="text/calendar" or url.lower().endswith(".ics"):
        found.extend(ics_events(body,org,url,root_source)); return found,[],ct
    for doc in jsonld_blocks(body):
        for x in walk(doc):
            if isinstance(x,dict) and is_event(x):
                e=normalize(x,org,url,root_source)
                if e: found.append(e)
    found.extend(reformatus_table_events(body,org,url,root_source))
    return found,links(body,url),ct

def source_event_allowed(event, source_cfg):
    """Apply explicit per-source inclusion and exclusion rules after extraction."""
    haystack=" ".join(clean_text(event.get(k)) for k in (
        "name","description","venue","address","sourceUrl","discoveredFrom"
    ))
    excluded=source_cfg.get("excludeRegex") or []
    if any(re.search(pattern,haystack,re.I) for pattern in excluded):
        return False
    included=source_cfg.get("includeRegex") or []
    if not included:
        return True
    return any(re.search(pattern,haystack,re.I) for pattern in included)

def source_error_status(ex):
    code=getattr(ex,"code",None)
    msg=str(ex)
    if code in (401,403):
        status="site-blocked"
    elif code==404:
        status="not-found"
    elif code==429:
        status="rate-limited"
    elif "CERTIFICATE_VERIFY_FAILED" in msg or "SSL:" in msg:
        status="tls-error"
    elif any(s in msg for s in ("Network is unreachable","No address associated with hostname","Name or service not known","Connection refused","timed out")):
        status="network-error"
    else:
        status="error"
    return status

def audit_calendar_source(org, source_cfg, country=None):
    """Distinguish empty feeds from incomplete detail retrieval; keep valid items."""
    source = source_cfg["url"]
    row = {
        "organizationId": org["id"], "source": source, "checkedAt": datetime.now(timezone.utc).isoformat(),
        "status": "unknown", "eventsFound": 0, "pagesChecked": 0,
        "detailPagesAttempted": 0, "detailCandidatesFound": 0, "detailIssues": {},
    }
    if source_cfg.get("inclusionRule") and not source_cfg.get("includeRegex"):
        row.update(status="configuration-error", error="inclusionRule requires includeRegex before automatic ingestion")
        return row, []

    def is_pdf(url, media_type):
        return media_type.split(";", 1)[0].strip().lower() == "application/pdf" or urlsplit(url).path.lower().endswith(".pdf")

    try:
        events, candidates, media_type = collect_page(source, org, source)
        row["pagesChecked"] = 1
        if is_pdf(source, media_type):
            row.update(status="parser-gap", error="PDF event source requires a dedicated parser")
            return row, []
        candidates = list(dict.fromkeys(candidates))
        row["detailCandidatesFound"] = len(candidates)
        selected = sorted(candidates, key=event_detail_priority)[:MAX_EVENT_DETAIL_PAGES]
        issues = row["detailIssues"]
        if len(candidates) > len(selected):
            issues["detail-budget"] = len(candidates) - len(selected)
        for url in selected:
            row["detailPagesAttempted"] += 1
            try:
                subevents, _, sub_type = collect_page(url, org, source)
                row["pagesChecked"] += 1
                issue = "parser-gap" if is_pdf(url, sub_type) else None
                if issue is None:
                    events.extend(subevents)
            except Exception as ex:
                issue = source_error_status(ex)
            if issue:
                issues[issue] = issues.get(issue, 0) + 1
                if issue == "rate-limited":
                    remaining = len(selected) - row["detailPagesAttempted"]
                    if remaining:
                        issues["rate-limited-deferred"] = remaining
                    break
        collected = [e for e in events if futureish(e["startDate"], e.get("endDate"))]
        collected = [e for e in dedupe_events(collected, country) if source_event_allowed(e, source_cfg)]
        row["eventsFound"] = len(collected)
        row["status"] = "partial" if row["detailIssues"] else ("ok-events" if collected else "ok-no-structured-event")
        return row, collected
    except Exception as ex:
        row.update(status=source_error_status(ex), error=str(ex)[:220])
        return row, []


def main():
    orgdb=json.loads(ORG_FILE.read_text(encoding="utf-8"))
    old=json.loads(EVENT_FILE.read_text(encoding="utf-8")) if EVENT_FILE.exists() else {"events":[]}
    merged={e["id"]:e for e in old.get("events",[]) if futureish(e.get("startDate"),e.get("endDate"))}
    for event in merged.values():
        event["startDate"]=normalize_iso_datetime(event.get("startDate"))
        event["endDate"]=normalize_iso_datetime(event.get("endDate"))
    health=[]
    def ingest_sources(org):
        """Return the canonical set of automatic event sources.

        calendarSources[].ingestEvents is the sole ingestion authority.
        eventSources is retained only as backwards-compatible directory metadata;
        every eventSources URL must also be mapped into calendarSources, which the
        directory validator enforces. This prevents a legacy-only URL from
        silently bypassing an explicit ingestion decision.
        """
        sources=[]
        for c in org.get("calendarSources") or []:
            if isinstance(c,dict) and c.get("ingestEvents") is True and c.get("url"):
                u=str(c["url"]).strip()
                if u and u not in sources:
                    cfg=dict(c); cfg["url"]=u; sources.append(cfg)
        return sources

    jobs=[(org,source_cfg) for org in orgdb["organizations"] for source_cfg in ingest_sources(org)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(audit_calendar_source,org,source_cfg,"at") for org,source_cfg in jobs]
        for future in as_completed(futures):
            row,collected=future.result()
            health.append(row)
            for e in collected:
                merged[e["id"]]=e
    health.sort(key=lambda x:(x["organizationId"],x["source"]))
    events=sorted(apply_editorial_event_details(keep_published_archive(dedupe_events(merged.values(), "at"),[e for e in old.get("events",[]) if normalize_event_alias(e,"at")["id"] == e["id"]])),key=lambda e:str(e.get("startDate","")))
    for e in events:
        existing=list(e.get("programCategories") or [])
        inferred=classify_program_categories(e)
        e["programCategories"]=list(dict.fromkeys(existing+inferred))
    events, archive = partition_events(events, old.get("archive", []))
    now=datetime.now(timezone.utc).isoformat()
    EVENT_FILE.write_text(json.dumps({"updated":now,"programCategoryDefinitions":PROGRAM_CATEGORY_DEFINITIONS,"events":events,"archive":archive},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    HEALTH_FILE.write_text(json.dumps({"updated":now,"sources":health},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"organizations={len(orgdb['organizations'])} sources={len(health)} events={len(events)}")

if __name__=="__main__": main()

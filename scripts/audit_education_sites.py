#!/usr/bin/env python3
from __future__ import annotations
import contextlib,hashlib,http.client,ipaddress,json,re,socket,ssl,threading,time,urllib.parse,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from html import unescape
from concurrent.futures import ThreadPoolExecutor,as_completed

ROOT=Path(__file__).resolve().parents[1]
EDU=ROOT/"data/education.json"
OUT=ROOT/"data/education-site-health.json"
UA="Mozilla/5.0 (compatible; DORAPP-EducationSiteAudit/1.1; +https://github.com/880rzz/DORAPP)"
TERMS={
 "hungarian":["ungarisch","magyar","hungarian"],
 "bilingual":["zweisprach","bilingual","kétnyelv"],
 "first_language":["erstsprach","muttersprach","herkunftssprach","elsőnyelv"],
 "minority":["minderheit","volksgruppe","népcsoport"]
}
LINK_HINT=re.compile(r"(ungar|magyar|sprach|language|unterricht|angebot|bildung|kindergarten|schule|stud|kurs|programm)",re.I)

def clean_html(raw:str)->str:
    raw=re.sub(r"<script\b[^>]*>.*?</script>"," ",raw,flags=re.I|re.S)
    raw=re.sub(r"<style\b[^>]*>.*?</style>"," ",raw,flags=re.I|re.S)
    raw=re.sub(r"<[^>]+>"," ",raw)
    return re.sub(r"\s+"," ",unescape(raw)).strip()

def fetch(url:str)->tuple[str,str]:
    last=None
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/xhtml+xml,*/*;q=0.8","Accept-Language":"hu,en;q=0.8,de;q=0.7"})
            with urllib.request.urlopen(req,timeout=12) as r:
                raw=r.read(2_000_000)
                ct=r.headers.get_content_type()
                return raw.decode(r.headers.get_content_charset() or "utf-8","replace"),ct
        except Exception as ex:
            last=ex
            code=getattr(ex,"code",None)
            transient_http=code in (429,500,502,503,504)
            transient_network=code is None
            should_retry=(transient_http and attempt<2) or (transient_network and attempt<1)
            if should_retry:
                time.sleep(1.5*(attempt+1))
                continue
            raise
    raise last

def internal_links(html:str,base:str)->list[str]:
    host=urllib.parse.urlparse(base).netloc
    out=[]
    for href in re.findall(r'href=["\']([^"\']+)["\']',html,re.I):
        u=urllib.parse.urljoin(base,unescape(href))
        u=urllib.parse.urldefrag(u)[0]
        p=urllib.parse.urlparse(u)
        if p.scheme not in ("http","https") or p.netloc!=host: continue
        if LINK_HINT.search(p.path+"?"+p.query) and u not in out:
            out.append(u)
    return out[:5]

def matches(text:str):
    low=text.casefold()
    found={}
    for group,terms in TERMS.items():
        hits=[t for t in terms if t.casefold() in low]
        if hits: found[group]=hits
    return found

def audit(inst):
    url=inst.get("website")
    row={
      "id":inst["id"],"name":inst["name"],"website":url,
      "checkedAt":datetime.now(timezone.utc).isoformat(),
      "status":"no-website" if not url else "unknown",
      "pagesChecked":0,"matches":{},"matchedUrls":[]
    }
    if not url:return row
    try:
        html,ct=fetch(url);row["pagesChecked"]=1
        if ct not in ("text/html","application/xhtml+xml"):
            row["status"]="non-html";return row
        page_matches=matches(clean_html(html))
        if page_matches:
            row["matches"]=page_matches;row["matchedUrls"].append(url)
        for u in internal_links(html,url):
            try:
                sub,subct=fetch(u);row["pagesChecked"]+=1
                if subct not in ("text/html","application/xhtml+xml"):continue
                m=matches(clean_html(sub))
                if m:
                    row["matchedUrls"].append(u)
                    for k,v in m.items():
                        row["matches"].setdefault(k,[])
                        row["matches"][k]=sorted(set(row["matches"][k]+v))
            except Exception:
                continue
        row["status"]="relevant-content-found" if row["matchedUrls"] else "reachable-no-relevant-keywords"
    except Exception as ex:
        code=getattr(ex,"code",None)
        msg=str(ex)
        if code in (401,403,429):
            row["status"]="site-blocked"
        elif "CERTIFICATE_VERIFY_FAILED" in msg or "SSL:" in msg:
            row["status"]="tls-error"
        elif any(s in msg for s in ("Network is unreachable","No address associated with hostname","Name or service not known","Connection refused","timed out")):
            row["status"]="network-error"
        else:
            row["status"]="error"
        row["error"]=msg[:220]
    return row


# This is a separate reachability / change signal, never proof that course dates,
# registration or availability have changed. The provider-site crawl is untouched.
MAX_EVIDENCE_BYTES = 2_000_000
EVIDENCE_MEDIA_TYPES = {"text/html", "application/xhtml+xml", "application/pdf"}


def evidence_url(source):
    if not isinstance(source, str):
        return None
    try:
        if any(c.isspace() or ord(c) < 32 for c in source):
            return None
        parsed = urllib.parse.urlsplit(source)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username is not None
                or parsed.password is not None or parsed.port not in (443, None)
                or "." not in host
                or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+", host)
                or host.endswith((".localhost", ".local", ".lan", ".internal", ".invalid", ".test"))):
            return None
        try:
            ipaddress.ip_address(host.rstrip("."))
            return None  # Only public DNS hostnames, not IP-literal destinations.
        except ValueError:
            pass
        if host.endswith("."):
            return None
        return urllib.parse.urlunsplit(("https", host, parsed.path or "/", parsed.query, ""))
    except ValueError:
        return None


def is_public_address(address):
    # Reject non-unicast and IPv6 transition addresses, including mapped IPv4.
    if not address.is_global or address.is_multicast or address.is_reserved:
        return False
    if isinstance(address, ipaddress.IPv6Address):
        return address.ipv4_mapped is None and address.sixtofour is None and address.teredo is None
    return True


class EvidenceHTTPSConnection(http.client.HTTPSConnection):
    """Connect to a vetted address while TLS still authenticates the URL hostname."""

    def __init__(self, host, address, timeout, context=None):
        if not is_public_address(address):
            raise ValueError("evidence destination is not public unicast")
        super().__init__(host, port=443, timeout=timeout, context=context or ssl.create_default_context())
        self.address = address
        self.evidence_socket = None
        self.expired = False

    def abort(self):
        self.expired = True
        if self.evidence_socket is not None:
            try:
                self.evidence_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def connect(self):
        family = socket.AF_INET if self.address.version == 4 else socket.AF_INET6
        raw = socket.socket(family, socket.SOCK_STREAM)
        self.evidence_socket = raw
        try:
            if self.expired:
                raise TimeoutError("evidence deadline elapsed")
            raw.settimeout(self.timeout)
            # A canonical numeric address connects directly without a second DNS lookup.
            raw.connect((str(self.address), 443))
            tls = self._context.wrap_socket(raw, server_hostname=self.host, do_handshake_on_connect=False)
            self.evidence_socket = self.sock = tls
            if self.expired:
                raise TimeoutError("evidence deadline elapsed")
            tls.do_handshake()
        except BaseException:
            self.evidence_socket.close()
            self.sock = None
            raise


@contextlib.contextmanager
def open_public_evidence(url, address, timeout):
    target = urllib.parse.urlsplit(url)
    connection = EvidenceHTTPSConnection(target.hostname, address, timeout)
    deadline = threading.Timer(timeout, connection.abort)
    deadline.daemon = True
    deadline.start()
    try:
        # http.client does not follow redirects or use authentication/cookie handlers.
        path = urllib.parse.urlunsplit(("", "", target.path, target.query, ""))
        connection.request("GET", path, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/pdf",
            "Accept-Encoding": "identity",
        })
        with connection.getresponse() as response:
            yield response
    finally:
        deadline.cancel()
        connection.close()


def evidence_observation(url, resolve=socket.getaddrinfo, open_url=open_public_evidence, proxy_settings=None):
    if evidence_url(url) != url or url is None:
        return {"status": "unsafe-url"}
    proxies = urllib.request.getproxies() if proxy_settings is None else proxy_settings
    if proxies.get("https") or proxies.get("all"):
        # Never route around a configured proxy, and the proxy cannot guarantee a pinned destination.
        return {"status": "proxy-pinning-unavailable"}
    try:
        host = urllib.parse.urlsplit(url).hostname
        addresses = {ipaddress.ip_address(address[4][0]) for address in resolve(host, 443, type=socket.SOCK_STREAM)}
        if not addresses or any(not is_public_address(address) for address in addresses):
            return {"status": "non-public-destination"}
        # Prefer IPv4 where available and make exactly one bounded HTTPS attempt.
        address = min(addresses, key=lambda a: (a.version, int(a)))
        with open_url(url, address, timeout=8) as response:
            media = response.headers.get_content_type()
            http_status = response.status
            result = {"httpStatus": http_status, "mediaType": media}
            if http_status != 200:
                status = "redirect" if 300 <= http_status < 400 else {
                    401: "site-blocked", 403: "site-blocked", 404: "not-found", 410: "not-found",
                    429: "rate-limited",
                }.get(http_status, "error")
                return {**result, "status": status}
            if media not in EVIDENCE_MEDIA_TYPES:
                return {**result, "status": "unsupported-media-type"}
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                return {**result, "status": "unsupported-content-encoding"}
            # Read at most one byte beyond our ceiling to find oversized documents.
            body = response.read(MAX_EVIDENCE_BYTES + 1)
            if len(body) > MAX_EVIDENCE_BYTES:
                return {**result, "status": "too-large"}
            length = response.headers.get("Content-Length", "")
            if not body or (length.isdecimal() and len(body) != int(length)):
                return {**result, "status": "incomplete-response"}
            return {**result, "status": "reachable", "sha256": hashlib.sha256(body).hexdigest()}
    except (OSError, ValueError, http.client.HTTPException):
        return {"status": "network-error"}


def evidence_record(url, observation, previous, now):
    previous = previous if isinstance(previous, dict) and previous.get("url") == url else {}
    row = {"url": url, "checkedAt": now, **observation}
    last_digest = previous.get("lastSuccessfulSha256")
    digest = observation.get("sha256")
    if digest:
        row["lastSuccessfulSha256"] = digest
        row["lastSuccessfulFetchAt"] = now
        row["lastChangedAt"] = now if last_digest and digest != last_digest else previous.get("lastChangedAt")
        row["change"] = "first-observation" if not last_digest else "changed" if digest != last_digest else "unchanged"
    else:
        row["lastSuccessfulSha256"] = last_digest
        row["lastSuccessfulFetchAt"] = previous.get("lastSuccessfulFetchAt")
        row["lastChangedAt"] = previous.get("lastChangedAt")
        row["change"] = "unknown"
    return row


def audit_evidence(insts, previous_rows, now, observe=evidence_observation):
    """Deduplicate document URLs (PDF page anchors are not distinct requests)."""
    groups = {}
    urls = {evidence_url(x.get("sourceUrl")) for x in insts}
    for url in sorted(urls - {None}):
        groups.setdefault(urllib.parse.urlsplit(url).hostname, []).append(url)
    previous = {}
    for row in previous_rows:
        prior = row.get("sourceEvidence") or {}
        u = prior.get("url")
        if u:
            previous[u] = prior

    def observe_host(host_urls):
        rows = {}
        limited = False
        for i, url in enumerate(host_urls):
            if limited:
                # A deferred URL was not fetched; do not mark its fetch time as current.
                row = evidence_record(url, {"status": "rate-limited-deferred"}, previous.get(url), now)
                row["checkedAt"] = (previous.get(url) or {}).get("checkedAt")
                row["deferredAt"] = now
            else:
                if i:
                    time.sleep(0.25)
                observation = observe(url)
                row = evidence_record(url, observation, previous.get(url), now)
                limited = observation["status"] == "rate-limited"
            rows[url] = row
        return rows

    checked = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for host_result in pool.map(observe_host, groups.values()):
            checked.update(host_result)
    return {
        inst["id"]: checked[url] if (url := evidence_url(inst.get("sourceUrl"))) else
        {"url": None, "checkedAt": now, "status": "unsafe-url" if inst.get("sourceUrl") else "no-source",
         "change": "unknown", "lastSuccessfulSha256": None, "lastSuccessfulFetchAt": None, "lastChangedAt": None}
        for inst in insts
    }


def main():
    db=json.loads(EDU.read_text(encoding="utf-8"))
    institutions=db.get("institutions", [])
    previous=json.loads(OUT.read_text(encoding="utf-8")).get("sites", []) if OUT.exists() else []
    rows=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures=[pool.submit(audit,x) for x in institutions]
        for f in as_completed(futures): rows.append(f.result())
    rows.sort(key=lambda x:x["id"])
    checks=audit_evidence(institutions, previous, datetime.now(timezone.utc).isoformat())
    for row in rows:
        row["sourceEvidence"]=checks[row["id"]]
    now=datetime.now(timezone.utc).isoformat()
    methodology="Canonical source reachability and bounded HTML/PDF byte comparison only; not verification of course dates, enrolment or availability."
    OUT.write_text(json.dumps({"updated":now,"sourceEvidenceMethod":methodology,"sites":rows},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("evidence_reachable=",sum(x["sourceEvidence"]["status"]=="reachable" for x in rows),
          "evidence_bytes_changed=",sum(x["sourceEvidence"]["change"]=="changed" for x in rows))
    print("institutions=",len(rows),
          "relevant=",sum(x["status"]=="relevant-content-found" for x in rows),
          "no_relevant=",sum(x["status"]=="reachable-no-relevant-keywords" for x in rows),
          "no_website=",sum(x["status"]=="no-website" for x in rows),
          "site_blocked=",sum(x["status"]=="site-blocked" for x in rows),
          "network_errors=",sum(x["status"]=="network-error" for x in rows),
          "tls_errors=",sum(x["status"]=="tls-error" for x in rows),
          "errors=",sum(x["status"]=="error" for x in rows))

if __name__=="__main__": main()

#!/usr/bin/env python3
"""Monitor known public event source reachability, separately from ingestion."""
import hashlib
import json
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

GOOD = {'ok', 'ok-non-html', 'parser-gap'}


def normalize(url):
    if not isinstance(url, str):
        return None
    try:
        p = urlsplit(url.strip())
        if p.scheme not in ('https', 'http') or not p.hostname or p.username or p.password:
            return None
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or '/', p.query, ''))
    except ValueError:
        return None


def inventory(data):
    rows = {}
    for path in sorted((data / 'countries').glob('*/organizations.json')):
        doc = json.loads(path.read_text(encoding='utf-8'))
        for org in doc.get('organizations', []):
            if org.get('entityClass') == 'activity':
                continue
            urls = {normalize(s.get('url')) for s in org.get('calendarSources') or [] if isinstance(s, dict)}
            urls.update(normalize(s) for s in org.get('eventSources') or [])
            rows[(path.parent.name, org['id'])] = urls - {None}
    return rows


def run(data, check, workers=8, per_host_delay=0.25):
    rows = inventory(data)
    hosts = defaultdict(threading.Lock)
    last_request = {}
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    dest = data / 'countries' / 'event-source-coverage.json'
    previous = json.loads(dest.read_text(encoding='utf-8')).get('sourceChecks', {}) if dest.exists() else {}
    urls = sorted({url for group in rows.values() for url in group})
    for url in urls:
        hosts[urlsplit(url).hostname]

    def probe(url):
        host = urlsplit(url).hostname
        with hosts[host]:
            wait = per_host_delay - (time.monotonic() - last_request.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            try:
                status, code, _, _ = check(url)
            finally:
                last_request[host] = time.monotonic()
        return status, code

    with ThreadPoolExecutor(max_workers=workers) as pool:
        result = dict(zip(urls, pool.map(probe, urls)))
    snapshot = {}
    for url, (status, code) in result.items():
        key = hashlib.sha256(url.encode()).hexdigest()
        snapshot[key] = {
            'lastAttemptAt': now,
            'lastSuccessfulFetchAt': now if status in GOOD else previous.get(key, {}).get('lastSuccessfulFetchAt'),
            'status': status,
            'httpStatus': code,
        }
    by_country = defaultdict(Counter)
    for (country, _id), sources in rows.items():
        counts = by_country[country]
        counts['organizations'] += 1
        if not sources:
            counts['noSourceOnRecord'] += 1
            continue
        counts['withSourceOnRecord'] += 1
        counts['organizationsAttempted'] += 1
        if all(result[url][0] in GOOD for url in sources):
            counts['allSourcesReachable'] += 1
        else:
            counts['oneOrMoreSourcesUnreachable'] += 1
    status_counts = Counter(status for status, _ in result.values())
    report = {
        'checkedAt': now,
        'method': 'HTTP reachability only; not event parsing, event absence, or calendar publication',
        'organizations': len(rows),
        'organizationsWithoutSourceOnRecord': sum(not group for group in rows.values()),
        'uniqueUrlsAttempted': len(result),
        'uniqueUrlsReachable': sum(status_counts[s] for s in GOOD),
        'sourceStatusCounts': dict(sorted(status_counts.items())),
        'countries': dict(sorted(by_country.items())),
        'sourceChecks': snapshot,
    }
    tmp = dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(dest)
    print(f'Calendar source health: {len(result)} distinct known URLs attempted; '
          f'{report["uniqueUrlsReachable"]} reached; '
          f'{report["organizationsWithoutSourceOnRecord"]}/{len(rows)} organizations without linked source')
    return report

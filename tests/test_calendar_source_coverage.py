import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import audit_calendar_source_coverage as audit


class CalendarSourceCoverageTest(unittest.TestCase):
    def test_reachability_is_deduplicated_and_no_source_is_not_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            for country, orgs in {
                'at': [{'id': 'a', 'calendarSources': [{'url': 'https://example.org/events#today', 'ingestEvents': False}]},
                       {'id': 'b'}, {'id': 'x', 'entityClass': 'activity'}],
                'de': [{'id': 'c', 'eventSources': ['https://EXAMPLE.org/events']}],
            }.items():
                target = data / 'countries' / country
                target.mkdir(parents=True)
                (target / 'organizations.json').write_text(json.dumps({'organizations': orgs}))
            calls = []
            def good(url):
                calls.append(url)
                return 'ok', 200, url, 'text/html'
            first = audit.run(data, good)
            self.assertEqual(calls, ['https://example.org/events'])
            self.assertEqual(first['organizations'], 3)
            self.assertEqual(first['organizationsWithoutSourceOnRecord'], 1)
            self.assertEqual(first['countries']['de']['allSourcesReachable'], 1)
            self.assertNotIn('https://example.org', (data / 'countries' / 'event-source-coverage.json').read_text())
            second = audit.run(data, lambda url: ('site-blocked', 403, url, ''))
            row = next(iter(second['sourceChecks'].values()))
            self.assertEqual(row['lastSuccessfulFetchAt'], first['checkedAt'])
            self.assertEqual(row['status'], 'site-blocked')
            self.assertEqual(second['countries']['at']['oneOrMoreSourcesUnreachable'], 1)
            self.assertEqual(second['uniqueUrlsReachable'], 0)

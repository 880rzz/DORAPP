import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from update_events import normalize,dedupe_events,apply_editorial_event_details
from event_time import upcoming
from datetime import datetime,timezone

class ViennaReviewedOccurrences(unittest.TestCase):
    def test_exact_source_timezone_correction_before_deduplication(self):
        db=json.loads((ROOT/'data/events.json').read_text())
        org=next(e for e in json.loads((ROOT/'data/organizations.json').read_text())['organizations'] if e['id']=='evangelikus-gyulekezet')
        for month,day in [(1,3),(2,14)]:
            date=f'2027-{month:02}-{day:02}'
            record=next(e for e in db['events'] if e['id']==f'evangelikus-gyulekezet-evangelikus-istentisztelet-becs-{date}')
            raw={'name':'EVANGÉLIKUS ISTENTISZTELET - BÉCS — Ausztriai Magyar Evangélikus Gyülekezet','startDate':date+'T15:00:00-0500','endDate':date+'T16:00:00-0500','location':{'name':'Markuskirche - Wien-Ottakring','address':'156 Thaliastraße\nWien, Wien, 1160\nÖsterreich'}}
            fixed=normalize(raw,org,record['sourceUrl'])
            self.assertEqual(fixed['id'],record['id'])
            self.assertEqual(fixed['startDate'],date+'T15:00:00+01:00')
            self.assertEqual(fixed['endDate'],date+'T16:00:00+01:00')
            self.assertEqual(len(apply_editorial_event_details(dedupe_events([record,fixed],'at'))),1)
            not_same=normalize(raw,org,'https://www.evangelikus-at.com/other-event')
            self.assertNotEqual(not_same['id'],record['id'])
            different=normalize({**raw,'startDate':date+'T17:00:00-0500'},org,record['sourceUrl'])
            self.assertNotEqual(different['id'],record['id'])
    def test_exhibition_range_and_no_guessed_availability(self):
        row=next(e for e in json.loads((ROOT/'data/events.json').read_text())['events'] if e['id']=='collegium-hungaricum-wien-zsolnay-2026-10-07-2027-01-14')
        self.assertTrue(upcoming(row['startDate'],row['endDate'],now=datetime(2027,1,1,tzinfo=timezone.utc)))
        self.assertEqual((row['startDate'],row['endDate']),('2026-10-07','2027-01-14'))
        self.assertIsNone(row['availability'])
        self.assertIn('előzetes bejelentkezéssel',row['description'])

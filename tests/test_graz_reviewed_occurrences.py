"""Exact source overrides must not relocate unreviewed events."""
import json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from update_events import apply_reviewed_source_occurrence
class GrazReview(unittest.TestCase):
 def test_source_rows(self):
  overrides=json.loads((ROOT/'data/event-editorial-details.json').read_text())
  rows=[(id,o) for id,o in overrides.items() if id.startswith('evangelikus-gyulekezet-evangelikus-istentisztelet-graz-2027-')]
  self.assertEqual(len(rows),4)
  for id,o in rows:
   s=o['reviewedSourceOccurrence'];raw={'id':'original','organizationId':s['organizationId'],'city':'Wien','state':'wien','name':s['originalName'],'startDate':o['originalStart'],'sourceUrl':o['eventSource']}
   row=apply_reviewed_source_occurrence(raw)
   self.assertEqual((row['id'],row['city'],row['state'],row['startDate'],row['endDate']),(id,'Graz','steiermark',o['startDate'],o['endDate']))
   for field,value in [('sourceUrl','https://example.test/other'),('name','Other event'),('startDate','2027-02-01T16:00:00-0500'),('organizationId','other'),('city','Linz')]:
    unrelated={**raw,field:value};self.assertEqual(apply_reviewed_source_occurrence(unrelated),unrelated)

import copy
from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from validate_civic_records import analyze, has_civic_documentation


class CivicRecordGateTests(unittest.TestCase):
    today=date(2026,12,4)

    def setUp(self):
        self.row={"organizationForm":"informal-public","civicEvidence":{
            "lastPublicActivityDate":"2026-10-14",
            "organizerSource":{"url":"https://example.org/program","operator":"Volunteer table",
                               "checkedAt":"2026-12-03","role":"public-organizer",
                               "supports":["name","hungarian-community","locality","activity"]},
            "independentSource":{"url":"https://example.net/community","operator":"City Library",
                                 "checkedAt":"2026-12-03","role":"institutional",
                                 "supports":["name","hungarian-community","locality"]}
        }, "evidenceSources":[{"url":"https://example.org/program","type":"official-social"},
                                {"url":"https://example.net/community","type":"institutional"}]}

    def test_informal_public_group_is_eligible_without_registration_or_own_domain(self):
        self.assertIsNone(analyze(self.row,self.today))
        self.assertTrue(has_civic_documentation(self.row))
        self.assertIsNone(analyze({"name":"Unclassified Legacy"},self.today))

    def test_same_operator_and_shared_host_are_not_independent(self):
        for key,value in (("operator","volunteer  table"),("url","https://www.example.org/main")):
            row=copy.deepcopy(self.row)
            row["civicEvidence"]["independentSource"][key]=value
            if key == "url":
                row["evidenceSources"][1]["url"] = value
            self.assertEqual(analyze(row,self.today),"independent-operators-not-documented")

    def test_old_activity_and_generic_press_source_do_not_pass(self):
        row=copy.deepcopy(self.row)
        row["civicEvidence"]["lastPublicActivityDate"]="2023-01-03"
        self.assertEqual(analyze(row,self.today),"current-public-activity-not-documented")
        self.row["civicEvidence"]["independentSource"]["supports"]=["name"]
        self.assertEqual(analyze(self.row,self.today),"civic-identity-or-locality-not-backed")

import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from organization_intake_pilot import (
    CHANNEL, FIXTURE, PROPOSAL, EditorDecision, VerifiedChannel, build_preview, verify_decision,
)


class OrganizationIntakePilotTest(unittest.TestCase):
    def setUp(self):
        self.record = copy.deepcopy(FIXTURE)
        self.proposal = copy.deepcopy(PROPOSAL)
        self.consumed = set()
        self.preview = build_preview(self.record, self.proposal, verified_channel=CHANNEL)
        self.decision = EditorDecision("pilot-fixture-editor", self.preview["previewDigest"])

    def check(self, decision=None):
        return verify_decision(
            self.record, self.proposal, verified_channel=CHANNEL,
            decision=self.decision if decision is None else decision, consumed_cases=self.consumed,
        )

    def test_command_line_uses_builtin_fixtures_and_never_publishes(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "organization_intake_pilot.py")],
            cwd="/tmp", check=True, capture_output=True, text=True,
        )
        output = json.loads(result.stdout)
        self.assertEqual(output["check"]["state"], "editor-decision-matches")
        self.assertFalse(output["check"]["published"])
        self.assertEqual(output["preview"]["diff"]["city"]["after"], "Próbaváros")

    def test_review_without_mutating_fixture_and_replay_rejected(self):
        self.assertFalse(self.check()["published"])
        self.assertEqual(self.record, FIXTURE)
        self.assertEqual(self.proposal, PROPOSAL)
        with self.assertRaisesRegex(ValueError, "already checked"):
            self.check()

    def test_no_channel_from_message_gives_authorization(self):
        for alleged_channel in (None, VerifiedChannel(CHANNEL.case_id, "pilot-fixture-other"),
                                {"organization_id": CHANNEL.organization_id}):
            with self.subTest(alleged_channel=alleged_channel), self.assertRaises(ValueError):
                build_preview(self.record, self.proposal, verified_channel=alleged_channel)
        self.proposal["editorApproved"] = True
        with self.assertRaisesRegex(ValueError, "unsupported proposal"):
            self.check()

    def test_different_editor_and_untrusted_decision_fail(self):
        for decision in (EditorDecision("unknown-editor", self.preview["previewDigest"]),
                         {"editor_id": "pilot-fixture-editor", "preview_digest": self.preview["previewDigest"]}):
            with self.subTest(decision=decision), self.assertRaisesRegex(ValueError, "no authorized"):
                self.check(decision)
        self.assertFalse(self.consumed)

    def test_updated_record_or_proposal_invalidates_old_preview(self):
        self.record["city"] = "Próbaváros"
        with self.assertRaisesRegex(ValueError, "another preview"):
            self.check()
        self.record = copy.deepcopy(FIXTURE)
        self.proposal["changes"].pop("city")
        with self.assertRaisesRegex(ValueError, "another preview"):
            self.check()

    def test_no_actual_record_or_contact_fields(self):
        self.record["id"] = "not-a-fixture"
        with self.assertRaisesRegex(ValueError, "not a supported synthetic"):
            self.check()
        self.record = copy.deepcopy(FIXTURE)
        self.proposal["changes"]["privateEmail"] = "contact@example.invalid"
        with self.assertRaisesRegex(ValueError, "unsupported or missing"):
            self.check()
        self.proposal = copy.deepcopy(PROPOSAL)
        self.proposal["changes"]["website"] = "https://external.example/community"
        with self.assertRaisesRegex(ValueError, "unsupported synthetic values"):
            self.check()


if __name__ == "__main__":
    unittest.main()

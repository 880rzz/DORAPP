"""Offline-only DÖR editor preview. Never consumes mail or writes public data."""
from copy import deepcopy
from dataclasses import dataclass
import json
import re

from organization_confirmation import profile_digest


@dataclass(frozen=True)
class VerifiedChannel:
    """Injected by the fixture harness, never parsed from a submitted proposal."""
    case_id: str
    organization_id: str


@dataclass(frozen=True)
class EditorDecision:
    """Injected by the fixture harness, separate from the proposed changes."""
    editor_id: str
    preview_digest: str


FIXTURE = {
    "id": "pilot-fixture-org",
    "name": "Kitalált DÖR-próbaszervezet",
    "city": "Mintaváros",
    "website": "https://organization.example.invalid/",
}
PROPOSAL = {
    "caseId": "pilot-fixture-001",
    "organizationId": "pilot-fixture-org",
    "changes": {"city": "Próbaváros", "website": "https://organization.example.invalid/community/"},
}
CHANNEL = VerifiedChannel("pilot-fixture-001", "pilot-fixture-org")
REVIEWERS = frozenset({"pilot-fixture-editor"})
CHANGES = {
    "city": frozenset({"Mintaváros", "Próbaváros"}),
    "website": frozenset({
        "https://organization.example.invalid/",
        "https://organization.example.invalid/community/",
    }),
}


def build_preview(record, proposal, *, verified_channel):
    """Build an in-memory diff from an explicitly authorized fixture case."""
    if type(record) is not dict or set(record) != set(FIXTURE):
        raise ValueError("not a supported synthetic record")
    if record["id"] != FIXTURE["id"] or record["name"] != FIXTURE["name"]:
        raise ValueError("not a supported synthetic organization")
    for field, allowed in CHANGES.items():
        if not isinstance(record[field], str) or record[field] not in allowed:
            raise ValueError("not a supported synthetic record value")
    if type(proposal) is not dict or set(proposal) != {"caseId", "organizationId", "changes"}:
        raise ValueError("unsupported proposal fields")
    case, identity = proposal["caseId"], proposal["organizationId"]
    if not isinstance(case, str) or not re.fullmatch(r"pilot-fixture-[0-9]{3}", case):
        raise ValueError("invalid synthetic case ID")
    if (verified_channel != CHANNEL or identity != record["id"] or
            identity != verified_channel.organization_id or case != verified_channel.case_id):
        raise ValueError("no fixture channel authorization for this case and organization")
    changes = proposal["changes"]
    if type(changes) is not dict or not changes or changes.keys() - CHANGES.keys():
        raise ValueError("proposal includes unsupported or missing fields")
    result = deepcopy(record)
    delta = {}
    for field, value in changes.items():
        if not isinstance(value, str) or value not in CHANGES[field]:
            raise ValueError("proposal contains unsupported synthetic values")
        if record[field] != value:
            delta[field] = {"before": record[field], "after": value}
            result[field] = value
    if not delta:
        raise ValueError("proposal does not change the record")
    details = {
        "mode": "fixture-only",
        "caseId": case,
        "organizationId": identity,
        "baseDigest": profile_digest(record),
        "resultDigest": profile_digest(result),
        "diff": delta,
    }
    return {**details, "previewDigest": profile_digest(details)}


def verify_decision(record, proposal, *, verified_channel, decision, consumed_cases):
    """Rebuild the diff at decision time; reject changed records and replay."""
    preview = build_preview(record, proposal, verified_channel=verified_channel)
    if type(decision) is not EditorDecision or decision.editor_id not in REVIEWERS:
        raise ValueError("no authorized fixture editor")
    if decision.preview_digest != preview["previewDigest"]:
        raise ValueError("editor decision belongs to another preview")
    if preview["caseId"] in consumed_cases:
        raise ValueError("fixture case already checked")
    consumed_cases.add(preview["caseId"])
    return {
        "mode": "fixture-only",
        "caseId": preview["caseId"],
        "previewDigest": preview["previewDigest"],
        "state": "editor-decision-matches",
        "published": False,
    }


def demo():
    preview = build_preview(FIXTURE, PROPOSAL, verified_channel=CHANNEL)
    decision = EditorDecision("pilot-fixture-editor", preview["previewDigest"])
    result = verify_decision(
        FIXTURE, PROPOSAL, verified_channel=CHANNEL, decision=decision, consumed_cases=set()
    )
    return {"preview": preview, "check": result}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(demo(), ensure_ascii=False, indent=2))

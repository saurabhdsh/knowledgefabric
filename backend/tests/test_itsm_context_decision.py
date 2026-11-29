"""ITSM Context Layer decisions must not remap escalate onto claims pay/deny defaults."""
from __future__ import annotations

from app.services.context.decision import resolve_decision, resolve_itsm_decision


def test_escalate_not_coerced_when_playbook_still_has_claims_routes():
    profile = {
        "name": "ServiceNow incident escalation context",
        "purpose": "Fail-closed ITSM operating contract for incidents.",
        "playbook": {
            "routes": ["pay", "deny", "hold", "human_review"],
            "default_route": "human_review",
        },
    }
    facts = {
        "incident_row_found": True,
        "incident_number": "INC0010001",
        "state": "In Progress",
        "priority": "1 - Critical",
        "major_incident": True,
        "escalation": 2,
        "cmdb_ci_id": "CI101",
        "made_sla": "false",
    }
    out = resolve_itsm_decision(profile, facts)
    assert out["decision"] == "escalate"
    assert out["confidence_0_1"] >= 0.9
    assert "escalate" in (out.get("reasoning_one_line") or "").lower()


def test_resolve_decision_prefers_itsm_for_incident_facts():
    profile = {
        "name": "ServiceNow incident escalation context",
        "purpose": "ITSM",
        "playbook": {"routes": ["pay", "deny", "hold", "human_review"], "default_route": "pay"},
    }
    facts = {
        "incident_row_found": True,
        "incident_number": "INC0010001",
        "state": "In Progress",
        "priority": "1",
        "major_incident": True,
        "escalation": 1,
        "cmdb_ci_id": "CI101",
    }
    out = resolve_decision(profile, facts)
    assert out["decision"] == "escalate"

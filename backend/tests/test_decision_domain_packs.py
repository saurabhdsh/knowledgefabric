"""Decision domain packs: claims / ITSM / fail-closed selection."""
from __future__ import annotations

from app.services.context.decision import (
    lock_context_decision,
    resolve_claims_decision,
    resolve_decision,
)
from app.services.context.packs import (
    CLAIMS_PACK,
    FAIL_CLOSED_PACK,
    ITSM_PACK,
    resolve_decision_pack,
)


def test_pack_resolves_itops_by_name():
    pack = resolve_decision_pack(
        {
            "name": "BFSI ITOPS incident context",
            "purpose": "Escalate/hold/auto_resolve for payment-rail incidents",
            "fabric_name": "itops_bfsi",
        }
    )
    assert pack.id == ITSM_PACK.id


def test_pack_resolves_claims_by_weave_domain():
    pack = resolve_decision_pack({"weave_domain": "insurance_claims"})
    assert pack.id == CLAIMS_PACK.id


def test_pack_resolves_itsm_by_routes_even_with_claims_defaults_mixed():
    pack = resolve_decision_pack(
        {
            "name": "Untitled",
            "playbook": {
                "routes": ["escalate", "hold", "auto_resolve", "human_review"],
                "default_route": "human_review",
            },
        }
    )
    assert pack.id == ITSM_PACK.id


def test_pack_fail_closed_for_unknown_domain():
    pack = resolve_decision_pack(
        {
            "name": "Untitled research notes",
            "purpose": "General Q&A",
            "domain_pack": "pharma_manufacturing",
        }
    )
    assert pack.id == FAIL_CLOSED_PACK.id


def test_query_inc_selects_itsm():
    pack = resolve_decision_pack({"name": "Untitled"}, query="What should we do for INC_00001?")
    assert pack.id == ITSM_PACK.id


def test_query_clm_selects_claims():
    pack = resolve_decision_pack({"name": "Untitled"}, query="Adjudicate CLM_10001")
    assert pack.id == CLAIMS_PACK.id


def test_resolve_decision_stamps_domain_pack():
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
    assert out["domain_pack"] == "itsm"


def test_claims_resolver_pay_path():
    profile = {
        "name": "Claims adjudication",
        "domain_pack": "claims",
        "playbook": {"routes": ["pay", "deny", "hold", "human_review"], "default_route": "human_review"},
    }
    facts = {
        "claim_row_found": True,
        "claim_id": "CLM_1",
        "claim_status": "Paid",
        "plan_id": "PLN-HMO",
    }
    out = resolve_claims_decision(profile, facts)
    assert out["decision"] == "pay"


def test_lock_context_inc_00001_escalate():
    profile = {
        "name": "BFSI ITOPS",
        "purpose": "itops bfsi incident routing",
        "domain_pack": "itsm",
        "playbook": {
            "routes": ["escalate", "hold", "auto_resolve", "human_review"],
            "default_route": "human_review",
        },
    }
    answer = (
        "## SUMMARY\nCard switch outage.\n\n"
        "## EVIDENCE\n"
        "- incident_id: INC_00001\n"
        "- state: Resolved\n"
        "- priority: P1\n"
        "- is_major: true\n"
        "- service_id: SVC_CARDAUTH\n"
        "- customer_impact_count: 12000\n"
    )
    locked, resolved = lock_context_decision(
        profile,
        query="Decide route for INC_00001",
        answer=answer,
    )
    assert resolved["decision"] == "escalate"
    assert resolved["domain_pack"] == "itsm"
    assert "## DECISION" in locked
    assert "escalate" in locked


def test_lock_unknown_domain_fail_closed():
    profile = {
        "name": "Mining ops notes",
        "domain_pack": "mining_operations",
        "playbook": {"routes": ["human_review"], "default_route": "human_review"},
    }
    locked, resolved = lock_context_decision(
        profile,
        query="What is the haul schedule?",
        answer="## SUMMARY\nNo structured incident or claim rows.\n",
    )
    assert resolved["decision"] == "human_review"
    assert resolved["domain_pack"] == "fail_closed"
    assert "fail closed" in (resolved.get("reasoning_one_line") or "").lower()
    assert "## DECISION" in locked

"""Synthetic ServiceNow Incident Operations fabric seed.

Builds a referential ITSM population that looks like real ServiceNow records
(number, short_description, state, priority, assignment_group, cmdb_ci, …)
with hero cases for Context Layer demos (P1 escalate / resolve / fail-closed).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple

# Fixed demo anchors (Context Layer + Test LLM)
HERO_P1_ESCALATE = "INC0010001"
HERO_P1_RESOLVED = "INC0010003"
HERO_P3_HOLD = "INC0010042"
INCIDENT_COUNT = 420

_STATES = [
    "New",
    "In Progress",
    "On Hold",
    "Resolved",
    "Closed",
    "Canceled",
]
_PRIORITIES = ["1 - Critical", "2 - High", "3 - Moderate", "4 - Low"]
_CATEGORIES = [
    ("Software", "Application"),
    ("Software", "Email"),
    ("Network", "Connectivity"),
    ("Network", "VPN"),
    ("Hardware", "Server"),
    ("Hardware", "Storage"),
    ("Database", "Performance"),
    ("Inquiry / Help", "Access"),
]
_SHORTS = [
    "Application latency spike",
    "User cannot authenticate",
    "Disk space critical",
    "Batch job failed",
    "API gateway 5xx errors",
    "Printer offline in floor wing",
    "SSO token refresh failures",
    "Database connection pool exhausted",
    "Monitoring alert storm",
    "Certificate expiry warning",
    "Queue backlog growing",
    "Mobile app crash on launch",
]


def _pick(rng: random.Random, items: List[Any]) -> Any:
    return items[rng.randrange(len(items))]


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_servicenow_incident_tables(
    seed: int = 42,
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, Any]]:
    """Return (tables, connection_info) for run_tabular_pipeline."""
    rng = random.Random(seed)
    base = datetime(2026, 3, 1, 8, 0, 0)

    users = [
        {
            "user_id": "USR101",
            "user_name": "john.doe",
            "name": "John Doe",
            "email": "john.doe@example.com",
            "department": "Claims Ops",
            "location": "Minneapolis",
            "title": "Claims Analyst",
        },
        {
            "user_id": "USR102",
            "user_name": "jane.doe",
            "name": "Jane Doe",
            "email": "jane.doe@example.com",
            "department": "Field Ops",
            "location": "Dallas",
            "title": "Field Technician",
        },
        {
            "user_id": "USR103",
            "user_name": "mark.evans",
            "name": "Mark Evans",
            "email": "mark.evans@example.com",
            "department": "Digital Claims",
            "location": "Tampa",
            "title": "API Engineer",
        },
        {
            "user_id": "USR104",
            "user_name": "priya.nair",
            "name": "Priya Nair",
            "email": "priya.nair@example.com",
            "department": "Service Desk",
            "location": "Chicago",
            "title": "L1 Analyst",
        },
        {
            "user_id": "USR105",
            "user_name": "alex.kim",
            "name": "Alex Kim",
            "email": "alex.kim@example.com",
            "department": "SRE",
            "location": "Seattle",
            "title": "Site Reliability Engineer",
        },
    ]
    for i in range(6, 41):
        users.append(
            {
                "user_id": f"USR{100 + i}",
                "user_name": f"user{i}",
                "name": f"User {i}",
                "email": f"user{i}@example.com",
                "department": _pick(rng, ["IT", "Ops", "Finance", "HR", "Engineering"]),
                "location": _pick(rng, ["MN", "TX", "FL", "IL", "WA", "NY", "CA"]),
                "title": _pick(rng, ["Analyst", "Engineer", "Manager", "Specialist"]),
            }
        )

    assignment_groups = [
        {
            "group_id": "GRP001",
            "group_name": "Service Desk",
            "manager": "Alice Johnson",
            "email": "service.desk@example.com",
        },
        {
            "group_id": "GRP002",
            "group_name": "Network Operations",
            "manager": "Bob Smith",
            "email": "netops@example.com",
        },
        {
            "group_id": "GRP003",
            "group_name": "App Support",
            "manager": "Carla Gomez",
            "email": "appsupport@example.com",
        },
        {
            "group_id": "GRP004",
            "group_name": "Database Administration",
            "manager": "Diego Ruiz",
            "email": "dba@example.com",
        },
        {
            "group_id": "GRP005",
            "group_name": "Major Incident Management",
            "manager": "Elena Park",
            "email": "mim@example.com",
        },
        {
            "group_id": "GRP006",
            "group_name": "Identity & Access",
            "manager": "Farah Ali",
            "email": "iam@example.com",
        },
    ]

    business_services = [
        {
            "service_id": "SVC101",
            "service_name": "Messaging Platform",
            "criticality": "High",
            "tier": "Tier 1",
            "owned_by": "USR105",
        },
        {
            "service_id": "SVC102",
            "service_name": "Secure Access",
            "criticality": "High",
            "tier": "Tier 1",
            "owned_by": "USR102",
        },
        {
            "service_id": "SVC103",
            "service_name": "Claims Core API",
            "criticality": "Critical",
            "tier": "Tier 0",
            "owned_by": "USR103",
        },
        {
            "service_id": "SVC104",
            "service_name": "Corporate Email",
            "criticality": "Critical",
            "tier": "Tier 0",
            "owned_by": "USR105",
        },
        {
            "service_id": "SVC105",
            "service_name": "HR Portal",
            "criticality": "Medium",
            "tier": "Tier 2",
            "owned_by": "USR104",
        },
        {
            "service_id": "SVC106",
            "service_name": "Data Warehouse",
            "criticality": "High",
            "tier": "Tier 1",
            "owned_by": "USR103",
        },
    ]

    cmdb_cis = [
        {
            "ci_id": "CI101",
            "ci_name": "email-prod-01",
            "ci_class": "cmdb_ci_linux_server",
            "environment": "prod",
            "operational_status": "Operational",
            "business_service_id": "SVC104",
            "support_group_id": "GRP003",
            "business_criticality": "1 - most critical",
        },
        {
            "ci_id": "CI102",
            "ci_name": "vpn-gateway-02",
            "ci_class": "cmdb_ci_netgear",
            "environment": "prod",
            "operational_status": "Operational",
            "business_service_id": "SVC102",
            "support_group_id": "GRP002",
            "business_criticality": "1 - most critical",
        },
        {
            "ci_id": "CI103",
            "ci_name": "claims-api-prod",
            "ci_class": "cmdb_ci_appl",
            "environment": "prod",
            "operational_status": "Operational",
            "business_service_id": "SVC103",
            "support_group_id": "GRP003",
            "business_criticality": "1 - most critical",
        },
        {
            "ci_id": "CI104",
            "ci_name": "exchange-mbx-cluster",
            "ci_class": "cmdb_ci_cluster",
            "environment": "prod",
            "operational_status": "Degraded",
            "business_service_id": "SVC104",
            "support_group_id": "GRP005",
            "business_criticality": "1 - most critical",
        },
        {
            "ci_id": "CI105",
            "ci_name": "hr-portal-web",
            "ci_class": "cmdb_ci_appl",
            "environment": "prod",
            "operational_status": "Operational",
            "business_service_id": "SVC105",
            "support_group_id": "GRP001",
            "business_criticality": "2 - somewhat critical",
        },
    ]
    for i in range(6, 36):
        svc = business_services[(i - 1) % len(business_services)]
        cmdb_cis.append(
            {
                "ci_id": f"CI{100 + i}",
                "ci_name": f"app-node-{i:02d}",
                "ci_class": _pick(
                    rng,
                    ["cmdb_ci_linux_server", "cmdb_ci_appl", "cmdb_ci_db_instance", "cmdb_ci_netgear"],
                ),
                "environment": _pick(rng, ["prod", "prod", "stage", "dev"]),
                "operational_status": _pick(rng, ["Operational", "Operational", "Repair in Progress"]),
                "business_service_id": svc["service_id"],
                "support_group_id": _pick(rng, assignment_groups)["group_id"],
                "business_criticality": _pick(
                    rng, ["1 - most critical", "2 - somewhat critical", "3 - less critical"]
                ),
            }
        )

    problems = [
        {
            "problem_id": "PRB001",
            "number": "PRB001",
            "short_description": "Recurring email queue saturation",
            "root_cause": "Capacity threshold breach on mailbox store",
            "state": "Root Cause Analysis",
        },
        {
            "problem_id": "PRB002",
            "number": "PRB002",
            "short_description": "VPN packet loss pattern",
            "root_cause": "Intermittent ISP route instability",
            "state": "Known Error",
        },
        {
            "problem_id": "PRB003",
            "number": "PRB003",
            "short_description": "Claims API GC pauses",
            "root_cause": "Memory pressure from burst traffic",
            "state": "Closed",
        },
    ]
    for i in range(4, 26):
        problems.append(
            {
                "problem_id": f"PRB{i:03d}",
                "number": f"PRB{i:03d}",
                "short_description": f"Recurring issue cluster {i}",
                "root_cause": _pick(rng, ["Capacity", "Config drift", "Vendor bug", "Unknown"]),
                "state": _pick(rng, ["New", "Root Cause Analysis", "Known Error", "Closed"]),
            }
        )

    change_requests = [
        {
            "change_id": "CHG1001",
            "number": "CHG1001",
            "short_description": "Increase mailbox store capacity",
            "change_type": "Standard",
            "state": "Implemented",
            "risk": "Low",
        },
        {
            "change_id": "CHG1002",
            "number": "CHG1002",
            "short_description": "ISP route failover for VPN",
            "change_type": "Normal",
            "state": "Scheduled",
            "risk": "Medium",
        },
        {
            "change_id": "CHG1003",
            "number": "CHG1003",
            "short_description": "Emergency heap tuning for Claims API",
            "change_type": "Emergency",
            "state": "Implemented",
            "risk": "High",
        },
    ]
    for i in range(4, 31):
        change_requests.append(
            {
                "change_id": f"CHG{1000 + i}",
                "number": f"CHG{1000 + i}",
                "short_description": f"Maintenance window change {i}",
                "change_type": _pick(rng, ["Standard", "Normal", "Emergency"]),
                "state": _pick(rng, ["New", "Assess", "Authorize", "Scheduled", "Implemented", "Closed"]),
                "risk": _pick(rng, ["Low", "Medium", "High"]),
            }
        )

    slas = [
        {
            "sla_id": "SLA001",
            "sla_name": "P1 Resolution SLA",
            "target_hours": 4,
            "breach_condition": "priority=1 AND state NOT IN Resolved,Closed",
        },
        {
            "sla_id": "SLA002",
            "sla_name": "P2 Resolution SLA",
            "target_hours": 8,
            "breach_condition": "priority=2 AND state NOT IN Resolved,Closed",
        },
        {
            "sla_id": "SLA003",
            "sla_name": "P3 Resolution SLA",
            "target_hours": 24,
            "breach_condition": "priority=3 AND state NOT IN Resolved,Closed",
        },
        {
            "sla_id": "SLA004",
            "sla_name": "P1 Response SLA",
            "target_hours": 1,
            "breach_condition": "priority=1 AND assigned_to IS EMPTY",
        },
    ]

    escalations = [
        {
            "escalation_id": "ESC001",
            "incident_number": HERO_P1_ESCALATE,
            "escalation_level": "2",
            "reason": "P1 messaging outage impacting enterprise email — MIM engaged",
            "state": "Active",
            "escalated_at": _iso(base + timedelta(hours=1, minutes=20)),
            "escalated_to_group_id": "GRP005",
        }
    ]

    incidents: List[Dict[str, Any]] = []

    # Hero 1: open P1 major incident — Context → escalate
    incidents.append(
        {
            "number": HERO_P1_ESCALATE,
            "incident_id": HERO_P1_ESCALATE,
            "sys_id": "a1b2c3d4e5f6010010001",
            "short_description": "Email service outage — mailbox store degraded",
            "description": (
                "Users across Claims Ops cannot send or receive mail. "
                "exchange-mbx-cluster shows degraded status; queue depth critical. "
                "Major Incident Management engaged."
            ),
            "priority": "1 - Critical",
            "impact": "1 - High",
            "urgency": "1 - High",
            "state": "In Progress",
            "category": "Software",
            "subcategory": "Email",
            "opened_at": _iso(base + timedelta(hours=9, minutes=10)),
            "resolved_at": "",
            "closed_at": "",
            "close_code": "",
            "close_notes": "",
            "caller_id": "USR101",
            "caller_user_id": "USR101",
            "assignment_group": "Service Desk",
            "assignment_group_id": "GRP001",
            "assigned_to": "USR104",
            "cmdb_ci": "email-prod-01",
            "cmdb_ci_id": "CI101",
            "business_service": "Corporate Email",
            "business_service_id": "SVC104",
            "problem_id": "PRB001",
            "change_id": "CHG1001",
            "sla_id": "SLA001",
            "sla_due": _iso(base + timedelta(hours=13, minutes=10)),
            "made_sla": "false",
            "escalation": "2",
            "major_incident": "true",
            "hold_reason": "",
            "knowledge_article": "",
            "work_notes": "MIM bridge open. Capacity team assessing store expansion.",
        }
    )

    # Hero 2: resolved P1 with emergency change — Context → auto_resolve
    incidents.append(
        {
            "number": HERO_P1_RESOLVED,
            "incident_id": HERO_P1_RESOLVED,
            "sys_id": "a1b2c3d4e5f6010010003",
            "short_description": "Claims API latency spike",
            "description": (
                "p95 latency on Claims Core API exceeded 2.5s. Emergency change CHG1003 "
                "applied heap tuning; metrics recovered. Close code Solved (Permanently)."
            ),
            "priority": "1 - Critical",
            "impact": "1 - High",
            "urgency": "1 - High",
            "state": "Resolved",
            "category": "Software",
            "subcategory": "Application",
            "opened_at": _iso(base + timedelta(days=1, hours=7, minutes=40)),
            "resolved_at": _iso(base + timedelta(days=1, hours=9, minutes=5)),
            "closed_at": "",
            "close_code": "Solved (Permanently)",
            "close_notes": "Resolved via emergency change CHG1003 heap tuning.",
            "caller_id": "USR103",
            "caller_user_id": "USR103",
            "assignment_group": "App Support",
            "assignment_group_id": "GRP003",
            "assigned_to": "USR105",
            "cmdb_ci": "claims-api-prod",
            "cmdb_ci_id": "CI103",
            "business_service": "Claims Core API",
            "business_service_id": "SVC103",
            "problem_id": "PRB003",
            "change_id": "CHG1003",
            "sla_id": "SLA001",
            "sla_due": _iso(base + timedelta(days=1, hours=11, minutes=40)),
            "made_sla": "true",
            "escalation": "0",
            "major_incident": "false",
            "hold_reason": "",
            "knowledge_article": "KB0012345",
            "work_notes": "Emergency change implemented; latency back under SLO.",
        }
    )

    # Hero 3: P3 incomplete CMDB — Context → hold
    incidents.append(
        {
            "number": HERO_P3_HOLD,
            "incident_id": HERO_P3_HOLD,
            "sys_id": "a1b2c3d4e5f6010010042",
            "short_description": "HR portal intermittent 404 on benefits page",
            "description": "Caller reports intermittent 404; CI linkage incomplete pending CMDB enrichment.",
            "priority": "3 - Moderate",
            "impact": "2 - Medium",
            "urgency": "3 - Low",
            "state": "On Hold",
            "category": "Software",
            "subcategory": "Application",
            "opened_at": _iso(base + timedelta(days=3, hours=14)),
            "resolved_at": "",
            "closed_at": "",
            "close_code": "",
            "close_notes": "",
            "caller_id": "USR102",
            "caller_user_id": "USR102",
            "assignment_group": "Service Desk",
            "assignment_group_id": "GRP001",
            "assigned_to": "USR104",
            "cmdb_ci": "",
            "cmdb_ci_id": "",
            "business_service": "HR Portal",
            "business_service_id": "SVC105",
            "problem_id": "",
            "change_id": "",
            "sla_id": "SLA003",
            "sla_due": _iso(base + timedelta(days=4, hours=14)),
            "made_sla": "true",
            "escalation": "0",
            "major_incident": "false",
            "hold_reason": "Awaiting CI identification from CMDB",
            "knowledge_article": "",
            "work_notes": "On hold — no cmdb_ci linked.",
        }
    )

    used_numbers = {HERO_P1_ESCALATE, HERO_P1_RESOLVED, HERO_P3_HOLD}
    n = 10004
    while len(incidents) < INCIDENT_COUNT:
        number = f"INC{n:07d}"
        n += 1
        if number in used_numbers:
            continue
        used_numbers.add(number)
        user = _pick(rng, users)
        group = _pick(rng, assignment_groups)
        ci = _pick(rng, cmdb_cis)
        svc_id = ci["business_service_id"]
        svc = next((s for s in business_services if s["service_id"] == svc_id), business_services[0])
        cat, sub = _pick(rng, _CATEGORIES)
        priority = _pick(rng, _PRIORITIES)
        state = _pick(rng, _STATES)
        opened = base + timedelta(days=rng.randint(0, 80), hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
        resolved = ""
        closed = ""
        close_code = ""
        close_notes = ""
        if state in ("Resolved", "Closed"):
            resolved_dt = opened + timedelta(hours=rng.randint(1, 48))
            resolved = _iso(resolved_dt)
            if state == "Closed":
                closed = _iso(resolved_dt + timedelta(hours=rng.randint(1, 24)))
            close_code = _pick(rng, ["Solved (Permanently)", "Solved (Work Around)", "Closed/Resolved by Caller", "Not Solved (Too Costly)"])
            close_notes = "Auto-seeded resolution notes."
        pri_num = priority[0]
        sla_id = {"1": "SLA001", "2": "SLA002", "3": "SLA003", "4": "SLA003"}.get(pri_num, "SLA003")
        target_h = {"1": 4, "2": 8, "3": 24, "4": 48}.get(pri_num, 24)
        problem = _pick(rng, problems) if rng.random() < 0.35 else None
        change = _pick(rng, change_requests) if rng.random() < 0.25 else None
        major = "true" if pri_num == "1" and state == "In Progress" and rng.random() < 0.08 else "false"
        esc = "2" if major == "true" else ("1" if pri_num == "1" and rng.random() < 0.15 else "0")
        hold_reason = "Awaiting customer" if state == "On Hold" else ""

        incidents.append(
            {
                "number": number,
                "incident_id": number,
                "sys_id": f"a1b2c3d4e5f6{n:010d}",
                "short_description": _pick(rng, _SHORTS),
                "description": f"Seeded ServiceNow-style incident {number} for {svc['service_name']}.",
                "priority": priority,
                "impact": _pick(rng, ["1 - High", "2 - Medium", "3 - Low"]),
                "urgency": _pick(rng, ["1 - High", "2 - Medium", "3 - Low"]),
                "state": state,
                "category": cat,
                "subcategory": sub,
                "opened_at": _iso(opened),
                "resolved_at": resolved,
                "closed_at": closed,
                "close_code": close_code,
                "close_notes": close_notes,
                "caller_id": user["user_id"],
                "caller_user_id": user["user_id"],
                "assignment_group": group["group_name"],
                "assignment_group_id": group["group_id"],
                "assigned_to": _pick(rng, users)["user_id"],
                "cmdb_ci": ci["ci_name"],
                "cmdb_ci_id": ci["ci_id"],
                "business_service": svc["service_name"],
                "business_service_id": svc["service_id"],
                "problem_id": problem["problem_id"] if problem else "",
                "change_id": change["change_id"] if change else "",
                "sla_id": sla_id,
                "sla_due": _iso(opened + timedelta(hours=target_h)),
                "made_sla": "true" if state in ("Resolved", "Closed") else _pick(rng, ["true", "false"]),
                "escalation": esc,
                "major_incident": major,
                "hold_reason": hold_reason,
                "knowledge_article": f"KB{rng.randint(10000, 99999)}" if rng.random() < 0.2 else "",
                "work_notes": "Population seed work note.",
            }
        )

    # Explicit relationship edges for ontology/KG demos (complement measured FKs)
    relationships: List[Dict[str, Any]] = []
    for inc in incidents[:80]:
        relationships.append(
            {
                "relationship_type": "reported_by",
                "from_entity": "incident",
                "from_id": inc["number"],
                "to_entity": "user",
                "to_id": inc["caller_user_id"],
            }
        )
        relationships.append(
            {
                "relationship_type": "assigned_to_group",
                "from_entity": "incident",
                "from_id": inc["number"],
                "to_entity": "assignment_group",
                "to_id": inc["assignment_group_id"],
            }
        )
        if inc.get("cmdb_ci_id"):
            relationships.append(
                {
                    "relationship_type": "impacts_ci",
                    "from_entity": "incident",
                    "from_id": inc["number"],
                    "to_entity": "cmdb_ci",
                    "to_id": inc["cmdb_ci_id"],
                }
            )
        if inc.get("problem_id"):
            relationships.append(
                {
                    "relationship_type": "linked_problem",
                    "from_entity": "incident",
                    "from_id": inc["number"],
                    "to_entity": "problem",
                    "to_id": inc["problem_id"],
                }
            )
        if inc.get("change_id"):
            relationships.append(
                {
                    "relationship_type": "resolved_by_change",
                    "from_entity": "incident",
                    "from_id": inc["number"],
                    "to_entity": "change_request",
                    "to_id": inc["change_id"],
                }
            )
        if inc.get("sla_id"):
            relationships.append(
                {
                    "relationship_type": "governed_by_sla",
                    "from_entity": "incident",
                    "from_id": inc["number"],
                    "to_entity": "sla",
                    "to_id": inc["sla_id"],
                }
            )

    for ci in cmdb_cis:
        relationships.append(
            {
                "relationship_type": "belongs_to_service",
                "from_entity": "cmdb_ci",
                "from_id": ci["ci_id"],
                "to_entity": "business_service",
                "to_id": ci["business_service_id"],
            }
        )

    relationships.append(
        {
            "relationship_type": "has_escalation",
            "from_entity": "incident",
            "from_id": HERO_P1_ESCALATE,
            "to_entity": "escalation",
            "to_id": "ESC001",
        }
    )

    tables: Dict[str, List[Dict[str, Any]]] = {
        "incidents": incidents,
        "users": users,
        "assignment_groups": assignment_groups,
        "cmdb_cis": cmdb_cis,
        "business_services": business_services,
        "problems": problems,
        "change_requests": change_requests,
        "slas": slas,
        "escalations": escalations,
        "relationships": relationships,
    }

    connection_info: Dict[str, Any] = {
        "type": "synthetic_servicenow_incident_seed",
        "platform": "ServiceNow",
        "tables": list(tables.keys()),
        "schema_tables": list(tables.keys()),
        "collections": list(tables.keys()),
        "per_collection": {name: len(rows) for name, rows in tables.items()},
        "record_type_counts": {name: len(rows) for name, rows in tables.items()},
        "domains": ["itsm", "servicenow", "incident", "cmdb", "sla"],
        "hero_incidents": {
            "escalate": HERO_P1_ESCALATE,
            "auto_resolve": HERO_P1_RESOLVED,
            "hold": HERO_P3_HOLD,
        },
        "incident_count": len(incidents),
    }
    return tables, connection_info


def itsm_context_profile_template(
    *,
    fabric_id: str,
    fabric_name: str,
    ontology_project_id: str | None = None,
    ontology_version_id: str | None = None,
) -> Dict[str, Any]:
    """Payload for POST /api/v1/agent/context-profiles (ITSM playbook)."""
    return {
        "name": "ServiceNow incident escalation context",
        "fabric_id": fabric_id,
        "fabric_name": fabric_name,
        "purpose": (
            "Fail-closed ITSM operating contract: agents must return "
            "escalate|hold|auto_resolve|human_review from ServiceNow fabric evidence."
        ),
        "ontology_project_id": ontology_project_id,
        "ontology_version_id": ontology_version_id,
        "scope": {
            "collections": [
                "incidents",
                "users",
                "assignment_groups",
                "cmdb_cis",
                "business_services",
                "problems",
                "change_requests",
                "slas",
                "escalations",
            ],
            "entity_types": [],
            "exclude_collections": [],
        },
        "rules": [
            {
                "id": "rule_0",
                "severity": "critical",
                "text": (
                    f"If the exact incident number (e.g. {HERO_P1_ESCALATE}) row is missing from "
                    "evidence → decision=human_review. Never invent state, priority, or close_code."
                ),
            },
            {
                "id": "rule_1",
                "severity": "critical",
                "text": (
                    "If priority is 1 - Critical AND (major_incident=true OR escalation>=1) AND "
                    "state is In Progress/New → decision=escalate."
                ),
            },
            {
                "id": "rule_2",
                "severity": "critical",
                "text": (
                    "If state is Resolved/Closed AND close_code is set AND an implemented change_id "
                    "is linked → decision=auto_resolve."
                ),
            },
            {
                "id": "rule_3",
                "severity": "critical",
                "text": (
                    "If state is On Hold OR cmdb_ci_id is empty on an open incident → decision=hold."
                ),
            },
            {
                "id": "rule_4",
                "severity": "warn",
                "text": "If made_sla=false on an open P1/P2 → prefer escalate or human_review.",
            },
            {
                "id": "rule_5",
                "severity": "info",
                "text": "Cite exact number, assignment_group, cmdb_ci, and state in reasoning_one_line.",
            },
            {
                "id": "rule_6",
                "severity": "info",
                "text": "confidence_0_1 < 0.7 → decision=human_review.",
            },
        ],
        "playbook": {
            "routes": ["escalate", "hold", "auto_resolve", "human_review"],
            "default_route": "human_review",
            "notes": (
                f"Demos: {HERO_P1_ESCALATE} open P1 major → escalate. "
                f"{HERO_P1_RESOLVED} resolved + CHG1003 → auto_resolve. "
                f"{HERO_P3_HOLD} on hold / no CI → hold. Missing INC → human_review."
            ),
        },
        "evidence_policy": {
            "require_table_or_passage": True,
            "prefer_kinds": ["table", "passage", "graph", "ontology"],
            "fail_closed": True,
        },
        "decision_schema": {
            "required_keys": [
                "decision",
                "confidence_0_1",
                "evidence_fields",
                "reasoning_one_line",
            ],
            "human_review_if_confidence_below": 0.7,
        },
        "memory_notes": [
            f"Hero escalate: {HERO_P1_ESCALATE} (email P1 major incident).",
            f"Hero auto_resolve: {HERO_P1_RESOLVED} (Claims API + emergency change).",
            f"Hero hold: {HERO_P3_HOLD} (On Hold, missing CI).",
        ],
    }

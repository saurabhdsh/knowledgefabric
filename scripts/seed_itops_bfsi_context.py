#!/usr/bin/env python3
"""Create + publish a BFSI ITOPS Context Layer on a Weave API.

Finds a fabric whose name/schema mentions itops/bfsi (or use --fabric-id),
then creates a fail-closed escalate/hold/auto_resolve/human_review context
tuned to the workspace.itops_bfsi / itops_domain demo heroes.

Usage:
  python scripts/seed_itops_bfsi_context.py \\
    --base-url https://cuweave.com \\
    --username Saurabh --password '...' \\
    [--fabric-id fabric_...]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


ITOPS_ROUTES = ["escalate", "hold", "auto_resolve", "human_review"]

SCOPE_COLLECTIONS = [
    "incidents",
    "business_services",
    "applications",
    "cmdb_cis",
    "employees",
    "assignment_groups",
    "changes",
    "problems",
    "vendors",
    "outages",
]

RULES = [
    {
        "id": "rule_0",
        "severity": "critical",
        "text": (
            "If the exact incident_id / incident_number is missing from evidence → decision=human_review. "
            "Never invent priority, state, service_id, or customer_impact_count."
        ),
    },
    {
        "id": "rule_1",
        "severity": "critical",
        "text": (
            "P1 Card switch authorization timeout / HSM crypto timeout (e.g. INC_00001) with major flag "
            "or outage bridge → decision=escalate. Cite incident_id, service_id=SVC_CARDAUTH, and impact count."
        ),
    },
    {
        "id": "rule_2",
        "severity": "critical",
        "text": (
            "P1 Core banking EOD batch delay (e.g. INC_00002) tied to CAB/hold change → decision=escalate "
            "(regulatory window). If only capacity/work-in-progress without P1 evidence → hold."
        ),
    },
    {
        "id": "rule_3",
        "severity": "critical",
        "text": (
            "P2 UPI / payments gateway error spike correlated with a change (e.g. INC_00003 + CHG_*) "
            "and resolution_code/change rollback evidence → decision=auto_resolve after rollback confirmation; "
            "if change linkage is missing → escalate."
        ),
    },
    {
        "id": "rule_4",
        "severity": "critical",
        "text": (
            "P3 AML screening queue backlog (e.g. INC_00004) still In Progress → decision=hold "
            "(capacity/problem track). Do not auto_resolve while state is open."
        ),
    },
    {
        "id": "rule_5",
        "severity": "warn",
        "text": (
            "If is_major=true or a major_incident_bridge/outage row is in evidence → prefer escalate "
            "unless a verified permanent fix is already in evidence."
        ),
    },
    {
        "id": "rule_6",
        "severity": "info",
        "text": (
            "Cite incident_id, service_id (or service_name), assignment_group_id, and any linked "
            "change_id/problem_id in reasoning_one_line."
        ),
    },
    {
        "id": "rule_7",
        "severity": "info",
        "text": "confidence_0_1 < 0.7 → decision=human_review.",
    },
]

PLAYBOOK = {
    "routes": ITOPS_ROUTES,
    "default_route": "human_review",
    "notes": (
        "BFSI ITOPS heroes: INC_00001 card-switch P1 → escalate; INC_00002 CBS EOD P1 → escalate; "
        "INC_00003 UPI P2 with change rollback → auto_resolve; INC_00004 AML P3 open → hold. "
        "Fail closed when the incident row is missing."
    ),
}

DECISION_SCHEMA = {
    "keys": ["decision", "confidence_0_1", "evidence_fields", "reasoning_one_line"],
    "decisions": ITOPS_ROUTES,
    "human_review_if_confidence_below": 0.7,
    "require_evidence": True,
}

MEMORY_NOTES = [
    {
        "text": (
            "Demo anchors on workspace.itops_bfsi.itops_domain: INC_00001 (P1 card auth), "
            "INC_00002 (P1 CBS EOD), INC_00003 (P2 UPI + change rollback), INC_00004 (P3 AML backlog)."
        )
    },
    {
        "text": (
            "Payment-rail criticality: SVC_CARDAUTH, SVC_UPI, SVC_CBS, SVC_ATM, SVC_SWIFT are "
            "customer/regulatory facing — P1/P2 on these default toward escalate unless fix evidence is explicit."
        )
    },
]


def _req(base: str, method: str, path: str, token: Optional[str] = None, body: Any = None) -> Dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base.rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"{method} {path} → HTTP {exc.code}: {detail[:500]}") from exc


def _login(base: str, username: str, password: str) -> str:
    payload = _req(base, "POST", "/api/v1/auth/login", body={"username": username, "password": password})
    token = ((payload.get("data") or {}).get("access_token")) or ""
    if not token:
        raise SystemExit(f"Login failed: {payload}")
    return token


def _find_itops_fabric(fabrics: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    scored = []
    for fab in fabrics:
        blob = " ".join(
            [
                str(fab.get("id") or ""),
                str(fab.get("name") or ""),
                str(fab.get("description") or ""),
                json.dumps(fab.get("connection_info") or {}),
                " ".join(str(t) for t in (fab.get("tags") or [])),
            ]
        ).lower()
        score = 0
        for token in ("itops_domain", "itops_bfsi", "itops", "bfsi"):
            if token in blob:
                score += 10 if token.startswith("itops_") else 3
        if score:
            scored.append((score, fab))
    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed BFSI ITOPS Context Layer")
    parser.add_argument("--base-url", default="https://cuweave.com")
    parser.add_argument("--username", default="Saurabh")
    parser.add_argument("--password", required=True)
    parser.add_argument("--fabric-id", default="")
    parser.add_argument("--name", default="BFSI ITOPS incident context")
    args = parser.parse_args()

    token = _login(args.base_url, args.username, args.password)
    fabrics = (_req(args.base_url, "GET", "/api/v1/knowledge/", token).get("data") or [])
    if not isinstance(fabrics, list):
        raise SystemExit("Unexpected fabrics payload")

    fabric = None
    if args.fabric_id:
        fabric = next((f for f in fabrics if f.get("id") == args.fabric_id), None)
        if not fabric:
            raise SystemExit(f"Fabric not found: {args.fabric_id}")
    else:
        fabric = _find_itops_fabric(fabrics)
        if not fabric:
            print("No ITOPS fabric found. Available fabrics:")
            for f in fabrics:
                print(f"  {f.get('id')}  {f.get('name')}")
            raise SystemExit("Pass --fabric-id explicitly")

    fabric_id = str(fabric["id"])
    fabric_name = str(fabric.get("name") or fabric_id)
    print(f"Using fabric: {fabric_id} | {fabric_name}")

    create_body = {
        "name": args.name,
        "fabric_id": fabric_id,
        "fabric_name": fabric_name,
        "purpose": (
            "Fail-closed BFSI IT operations contract: agents must return "
            "escalate|hold|auto_resolve|human_review from ITOPS fabric evidence "
            "(incidents, services, changes, outages)—not free-form narrative."
        ),
        "scope": {
            "collections": SCOPE_COLLECTIONS,
            "entity_types": [],
            "exclude_collections": [],
        },
        "rules": RULES,
        "playbook": PLAYBOOK,
        "evidence_policy": {
            "require_table_or_passage": True,
            "prefer_kinds": ["table", "passage", "graph", "ontology"],
            "fail_closed": True,
        },
        "decision_schema": DECISION_SCHEMA,
        "memory_notes": MEMORY_NOTES,
    }

    created = _req(args.base_url, "POST", "/api/v1/agent/context-profiles", token, create_body)
    profile = created.get("data") or {}
    context_id = profile.get("id")
    if not context_id:
        raise SystemExit(f"Create failed: {created}")
    print(f"Created context: {context_id}")

    published = _req(
        args.base_url,
        "POST",
        f"/api/v1/agent/context-profiles/{context_id}/publish",
        token,
        {},
    )
    pub = published.get("data") or {}
    print(f"Published: {pub.get('id')} status={pub.get('status')} version={pub.get('version')}")
    print("\nAttach in Test LLM / agents with:")
    print(f"  fabric_id  = {fabric_id}")
    print(f"  context_id = {context_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

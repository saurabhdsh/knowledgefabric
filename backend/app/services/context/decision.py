"""Deterministic Context Layer adjudication over retrieved fabric facts.

Prompted LLMs still narrate; this module locks ``## DECISION`` from structured
evidence so the same fabric + context + claim does not flip between routes.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# Common chronic codes in the Databricks claims_demo seed + Cost of Care CSNP set.
_CHRONIC_DX = {
    "I10",
    "E11.9",
    "E11.65",
    "F32.9",
    "K21.9",
    "J44.9",
    "J44.1",
    "J44.0",
    "N18.3",
    "N18.4",
    "N18.5",
    "N18.6",
    "I50.9",
    "I25.10",
}

_PAID = {"paid", "approved"}
_DENIED = {"denied"}
_HOLD_STATUS = {"pending", "under review", "under_review", "in review"}


def _norm(value: Any) -> str:
    return str(value or "").strip()


def _norm_upper(value: Any) -> str:
    return _norm(value).upper()


def _is_csnp_plan(plan_id: str) -> bool:
    p = plan_id.upper().replace(" ", "")
    return "CSNP" in p or p.startswith("PLN-CSNP") or p.startswith("PLN_CSNP")


def _is_chronic(dx: str, chronic_flag: Optional[bool]) -> Optional[bool]:
    if chronic_flag is not None:
        return bool(chronic_flag)
    code = _norm_upper(dx)
    if not code:
        return None
    if code in _CHRONIC_DX:
        return True
    # Unknown code → undetermined (do not invent chronic=true)
    return False if code else None


def _row_get(row: Dict[str, Any], *names: str) -> Any:
    if not isinstance(row, dict):
        return None
    lower = {str(k).lower(): v for k, v in row.items()}
    for name in names:
        if name.lower() in lower and lower[name.lower()] not in (None, ""):
            return lower[name.lower()]
    return None


def extract_adjudication_facts(
    *,
    query: str,
    entities: Optional[List[Dict[str, Any]]] = None,
    entity_rows: Optional[List[Dict[str, Any]]] = None,
    answer: str = "",
) -> Dict[str, Any]:
    """Pull claim/member/plan/dx facts from entity rows and answer text."""
    facts: Dict[str, Any] = {
        "claim_id": None,
        "member_id": None,
        "plan_id": None,
        "claim_status": None,
        "diagnosis_code": None,
        "chronic": None,
        "denial_reason": None,
        "claim_row_found": False,
        "sources": [],
    }

    q = query or ""
    for m in re.finditer(r"\b(CLM[-_]?\d+)\b", q, re.I):
        facts["claim_id"] = facts["claim_id"] or m.group(1).upper().replace("-", "_")
    for m in re.finditer(r"\b((?:MBR|MEM)[-_]?\d+)\b", q, re.I):
        facts["member_id"] = facts["member_id"] or m.group(1).upper().replace("-", "_")
    for m in re.finditer(r"\b(PLN[-_][A-Z0-9]+(?:[-_][A-Z0-9]+)?)\b", q, re.I):
        facts["plan_id"] = facts["plan_id"] or m.group(1).upper()

    rows: List[Dict[str, Any]] = []
    for item in entity_rows or []:
        if isinstance(item, dict) and isinstance(item.get("row"), dict):
            rows.append(item)
        elif isinstance(item, dict) and item.get("table"):
            rows.append({"table": item.get("table"), "row": item})

    # Lightweight entities list from API (no full row) — still capture ids.
    for ent in entities or []:
        if not isinstance(ent, dict):
            continue
        table = str(ent.get("table") or "").lower()
        col = str(ent.get("column") or ent.get("matched_column") or "").lower()
        val = _norm(ent.get("value") or ent.get("matched_value"))
        if not val:
            continue
        if "claim" in table and "claim_id" in col:
            facts["claim_id"] = facts["claim_id"] or val
            facts["claim_row_found"] = True
            facts["sources"].append("entity:claim_id")
        if "member" in table and "member_id" in col:
            facts["member_id"] = facts["member_id"] or val
            facts["sources"].append("entity:member_id")
        if "plan" in table and "plan_id" in col:
            facts["plan_id"] = facts["plan_id"] or val
            facts["sources"].append("entity:plan_id")

    for item in rows:
        table = str(item.get("table") or "").lower()
        row = item.get("row") or {}
        if "claim" in table and "line" not in table and "event" not in table:
            facts["claim_row_found"] = True
            facts["claim_id"] = facts["claim_id"] or _norm(_row_get(row, "claim_id"))
            facts["member_id"] = facts["member_id"] or _norm(_row_get(row, "member_id"))
            facts["plan_id"] = facts["plan_id"] or _norm(_row_get(row, "plan_id"))
            facts["claim_status"] = facts["claim_status"] or _norm(
                _row_get(row, "claim_status", "status")
            )
            facts["diagnosis_code"] = facts["diagnosis_code"] or _norm(
                _row_get(row, "diagnosis_code", "dx", "primary_diagnosis", "icd10")
            )
            facts["denial_reason"] = facts["denial_reason"] or _norm(
                _row_get(row, "denial_reason", "deny_reason")
            )
            facts["sources"].append("row:claims")
        if "member" in table:
            facts["member_id"] = facts["member_id"] or _norm(_row_get(row, "member_id"))
            facts["plan_id"] = facts["plan_id"] or _norm(_row_get(row, "plan_id"))
            facts["sources"].append("row:members")
        if table in {"plans", "plan"} or table.endswith(".plans"):
            facts["plan_id"] = facts["plan_id"] or _norm(_row_get(row, "plan_id"))
            facts["sources"].append("row:plans")
        if "diagnosis" in table:
            code = _norm(_row_get(row, "diagnosis_code", "code", "icd10"))
            if code:
                facts["diagnosis_code"] = facts["diagnosis_code"] or code
            flag = _row_get(row, "chronic", "is_chronic")
            if flag is not None:
                facts["chronic"] = bool(flag) if not isinstance(flag, str) else flag.lower() in {
                    "true",
                    "1",
                    "yes",
                }
            facts["sources"].append("row:diagnosis")

        for rel_key in ("parents", "children"):
            for rel in item.get(rel_key) or []:
                if not isinstance(rel, dict):
                    continue
                rtable = str(rel.get("table") or "").lower()
                rrow = rel.get("row") or {}
                if "diagnosis" in rtable:
                    code = _norm(_row_get(rrow, "diagnosis_code", "code", "icd10"))
                    if code:
                        facts["diagnosis_code"] = facts["diagnosis_code"] or code
                    flag = _row_get(rrow, "chronic", "is_chronic")
                    if flag is not None and facts["chronic"] is None:
                        facts["chronic"] = (
                            bool(flag)
                            if not isinstance(flag, str)
                            else flag.lower() in {"true", "1", "yes"}
                        )

    # Fallback: scrape model evidence text when table_store rows were thin.
    text = answer or ""
    if not facts["claim_status"]:
        m = re.search(
            r"claim[_\s-]*status\s*[:=]\s*([A-Za-z ]+)",
            text,
            re.I,
        ) or re.search(r"\bstatus\s*[:=]\s*(Paid|Denied|Pending|Approved|Under Review)\b", text, re.I)
        if m:
            facts["claim_status"] = m.group(1).strip()
            facts["sources"].append("answer:status")
    if not facts["diagnosis_code"]:
        m = re.search(r"\b([A-Z]\d{2}(?:\.\d{1,2})?)\b", text)
        if m:
            facts["diagnosis_code"] = m.group(1)
            facts["sources"].append("answer:dx")
    if facts["claim_id"] and re.search(re.escape(str(facts["claim_id"])), text, re.I):
        facts["claim_row_found"] = facts["claim_row_found"] or bool(facts["claim_status"])

    facts["chronic"] = _is_chronic(str(facts["diagnosis_code"] or ""), facts.get("chronic"))
    return facts


def _is_itsm_playbook(profile: Dict[str, Any]) -> bool:
    """Backward-compatible ITSM detector — delegates to decision pack registry."""
    from app.services.context.packs import ITSM_PACK, resolve_decision_pack

    return resolve_decision_pack(profile or {}).id == ITSM_PACK.id


def extract_incident_facts(
    *,
    query: str,
    entities: Optional[List[Dict[str, Any]]] = None,
    entity_rows: Optional[List[Dict[str, Any]]] = None,
    answer: str = "",
) -> Dict[str, Any]:
    """Pull incident / CMDB / SLA facts from entity rows and answer text."""
    facts: Dict[str, Any] = {
        "incident_number": None,
        "state": None,
        "priority": None,
        "major_incident": None,
        "escalation": None,
        "cmdb_ci_id": None,
        "change_id": None,
        "problem_id": None,
        "close_code": None,
        "hold_reason": None,
        "made_sla": None,
        "assignment_group": None,
        "service_id": None,
        "short_description": None,
        "customer_impact_count": None,
        "incident_row_found": False,
        "sources": [],
    }

    q = query or ""
    # ServiceNow INC0012345 and BFSI demo INC_00001 / INC-00001
    for m in re.finditer(r"\b(INC[_-]?\d+)\b", q, re.I):
        facts["incident_number"] = facts["incident_number"] or m.group(1).upper()

    rows: List[Dict[str, Any]] = []
    for item in entity_rows or []:
        if isinstance(item, dict) and isinstance(item.get("row"), dict):
            rows.append(item)
        elif isinstance(item, dict) and item.get("table"):
            rows.append({"table": item.get("table"), "row": item})

    for ent in entities or []:
        if not isinstance(ent, dict):
            continue
        table = str(ent.get("table") or "").lower()
        col = str(ent.get("column") or ent.get("matched_column") or "").lower()
        val = _norm(ent.get("value") or ent.get("matched_value"))
        if not val:
            continue
        if "incident" in table and col in {"number", "incident_id", "incident_number"}:
            facts["incident_number"] = facts["incident_number"] or val.upper()
            facts["incident_row_found"] = True
            facts["sources"].append("entity:incident_number")

    for item in rows:
        table = str(item.get("table") or "").lower()
        row = item.get("row") or {}
        if "incident" in table:
            facts["incident_row_found"] = True
            facts["incident_number"] = facts["incident_number"] or _norm(
                _row_get(row, "number", "incident_id", "incident_number")
            ).upper()
            facts["state"] = facts["state"] or _norm(_row_get(row, "state"))
            facts["priority"] = facts["priority"] or _norm(_row_get(row, "priority"))
            major = _row_get(row, "major_incident", "is_major", "major")
            if major is not None and facts["major_incident"] is None:
                if isinstance(major, bool):
                    facts["major_incident"] = major
                else:
                    facts["major_incident"] = str(major).strip().lower() in {"true", "1", "yes"}
            facts["escalation"] = facts["escalation"] or _norm(_row_get(row, "escalation"))
            facts["cmdb_ci_id"] = facts["cmdb_ci_id"] or _norm(
                _row_get(row, "cmdb_ci_id", "ci_id")
            )
            facts["change_id"] = facts["change_id"] or _norm(_row_get(row, "change_id"))
            facts["problem_id"] = facts["problem_id"] or _norm(_row_get(row, "problem_id"))
            facts["close_code"] = facts["close_code"] or _norm(
                _row_get(row, "close_code", "resolution_code")
            )
            facts["hold_reason"] = facts["hold_reason"] or _norm(_row_get(row, "hold_reason"))
            facts["made_sla"] = facts["made_sla"] or _norm(_row_get(row, "made_sla"))
            facts["assignment_group"] = facts["assignment_group"] or _norm(
                _row_get(row, "assignment_group", "assignment_group_id")
            )
            facts["service_id"] = facts["service_id"] or _norm(_row_get(row, "service_id"))
            facts["short_description"] = facts["short_description"] or _norm(
                _row_get(row, "short_description", "description")
            )
            impact = _row_get(row, "customer_impact_count", "customers_impacted")
            if impact not in (None, "") and facts["customer_impact_count"] is None:
                facts["customer_impact_count"] = impact
            facts["sources"].append("row:incidents")
        if "escalation" in table:
            facts["escalation"] = facts["escalation"] or _norm(
                _row_get(row, "escalation_level", "escalation")
            )
            facts["sources"].append("row:escalations")

    text = answer or ""
    if not facts["state"]:
        m = re.search(
            r"\bstate\s*[:=]\s*(New|In Progress|On Hold|Resolved|Closed|Canceled)\b",
            text,
            re.I,
        )
        if m:
            facts["state"] = m.group(1)
            facts["sources"].append("answer:state")
    if facts["priority"] is None or facts["priority"] == "":
        m = re.search(r"\bpriority\s*[:=]\s*(P?[1-4]|Critical|High)\b", text, re.I)
        if m:
            facts["priority"] = m.group(1)
            facts["sources"].append("answer:priority")
    if facts["major_incident"] is None:
        if re.search(r"\b(is_major|major(?:\s+incident)?)\s*[:=]\s*(true|yes|1)\b", text, re.I) or re.search(
            r"\bmajor incident\b", text, re.I
        ):
            facts["major_incident"] = True
            facts["sources"].append("answer:major")
    if not facts["service_id"]:
        m = re.search(r"\b(SVC_[A-Z0-9]+)\b", text)
        if m:
            facts["service_id"] = m.group(1)
            facts["sources"].append("answer:service_id")
    if not facts["close_code"]:
        m = re.search(
            r"\b(?:resolution_code|close_code)\s*[:=]\s*([A-Za-z0-9 _/-]+)",
            text,
            re.I,
        )
        if m:
            facts["close_code"] = m.group(1).strip()
            facts["sources"].append("answer:close_code")
    if facts["incident_number"] and re.search(
        re.escape(str(facts["incident_number"])), text, re.I
    ):
        facts["incident_row_found"] = facts["incident_row_found"] or bool(facts["state"])

    return facts


_ITSM_ROUTES = ("escalate", "hold", "auto_resolve", "human_review")
_CLAIMS_ROUTES = frozenset({"pay", "deny", "hold", "human_review"})


def resolve_itsm_decision(
    profile: Dict[str, Any],
    facts: Dict[str, Any],
) -> Dict[str, Any]:
    """Lock escalate|hold|auto_resolve|human_review from incident facts."""
    playbook = profile.get("playbook") or {}
    routes = [str(r).strip().lower() for r in (playbook.get("routes") or []) if str(r).strip()]
    # UI "Create context" still seeds claims routes (pay/deny/…). If this is an
    # ITSM profile, never coerce escalate → human_review just because pay/deny
    # were left as the playbook defaults.
    route_set = set(routes)
    claims_defaults_only = bool(route_set) and route_set <= _CLAIMS_ROUTES and not (
        route_set & {"escalate", "auto_resolve", "reassign"}
    )
    if not routes or claims_defaults_only:
        routes = list(_ITSM_ROUTES)
    default = str(playbook.get("default_route") or "human_review").strip().lower()
    if default not in routes or default in {"pay", "deny"}:
        default = "human_review" if "human_review" in routes else routes[-1]

    def _ok(route: str) -> str:
        if route in routes:
            return route
        # Keep the intended ITSM decision even if the saved playbook omitted it.
        if route in _ITSM_ROUTES:
            return route
        return default

    evidence_fields: List[str] = []
    for key in (
        "incident_number",
        "state",
        "priority",
        "major_incident",
        "escalation",
        "cmdb_ci_id",
        "change_id",
        "problem_id",
        "close_code",
        "hold_reason",
        "made_sla",
        "assignment_group",
        "service_id",
        "short_description",
        "customer_impact_count",
    ):
        if facts.get(key) not in (None, ""):
            evidence_fields.append(key)

    found = bool(facts.get("incident_row_found") or facts.get("state"))
    if not found:
        return {
            "decision": _ok("human_review"),
            "confidence_0_1": 0.35,
            "evidence_fields": evidence_fields or ["none"],
            "reasoning_one_line": "Exact incident row missing from evidence — fail closed to human_review.",
            "resolver": "deterministic",
            "facts": facts,
        }

    state = _norm(facts.get("state")).lower()
    priority = _norm(facts.get("priority"))
    pri_u = priority.upper().replace(" ", "")
    pri_critical = (
        priority.startswith("1")
        or pri_u.startswith("P1")
        or pri_u in {"CRITICAL", "1 - CRITICAL"}
    )
    pri_high = pri_critical or priority.startswith("2") or pri_u.startswith("P2") or pri_u in {"HIGH"}
    major = bool(facts.get("major_incident"))
    try:
        esc_level = int(float(_norm(facts.get("escalation") or "0") or 0))
    except (TypeError, ValueError):
        esc_level = 0
    cmdb = _norm(facts.get("cmdb_ci_id"))
    change_id = _norm(facts.get("change_id"))
    close_code = _norm(facts.get("close_code"))
    hold_reason = _norm(facts.get("hold_reason"))
    made_sla = _norm(facts.get("made_sla")).lower()
    service_id = _norm(facts.get("service_id")).upper()
    short_desc = _norm(facts.get("short_description")).lower()
    close_l = close_code.lower()
    rollback_fix = any(
        token in close_l
        for token in ("rollback", "permanent fix", "workaround", "vendor defect", "config fix", "capacity")
    )
    critical_rail = service_id in {
        "SVC_CARDAUTH",
        "SVC_CBS",
        "SVC_UPI",
        "SVC_ATM",
        "SVC_SWIFT",
        "SVC_IMPS",
    } or any(
        token in short_desc
        for token in ("card switch", "authorization timeout", "core banking", "eod", "upi", "hsm")
    )

    # P1/major payment-rail or MIM posture → escalate (even if already Resolved).
    if pri_critical and (major or esc_level >= 1 or made_sla == "false" or critical_rail):
        return {
            "decision": _ok("escalate"),
            "confidence_0_1": 0.95,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"P1 incident {facts.get('incident_number')} with "
                f"{'major/MIM' if major else 'critical rail/SLA'} posture"
                + (f" on {service_id}" if service_id else "")
                + " — escalate."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if pri_critical and state in {"new", "in progress"}:
        return {
            "decision": _ok("escalate"),
            "confidence_0_1": 0.9,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": f"Open P1 incident {facts.get('incident_number')} — escalate.",
            "resolver": "deterministic",
            "facts": facts,
        }

    # Resolved/closed with verified fix + change, and not a P1/major MIM case.
    if state in {"resolved", "closed"} and change_id and (close_code or rollback_fix) and not major:
        return {
            "decision": _ok("auto_resolve"),
            "confidence_0_1": 0.94,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"Incident {facts.get('incident_number')} is {facts.get('state')} with "
                f"fix/rollback evidence and change {change_id} — auto_resolve."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if state in {"resolved", "closed"} and change_id and rollback_fix and pri_high and not pri_critical:
        return {
            "decision": _ok("auto_resolve"),
            "confidence_0_1": 0.92,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"P2 incident {facts.get('incident_number')} resolved via change rollback "
                f"{change_id} — auto_resolve."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if state in {"on hold"} or (
        state in {"new", "in progress"} and not cmdb and not service_id and not pri_critical
    ):
        return {
            "decision": _ok("hold"),
            "confidence_0_1": 0.91,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"Incident {facts.get('incident_number')} is hold-eligible "
                f"({facts.get('state')}"
                + (f"; {hold_reason}" if hold_reason else "")
                + ("; missing cmdb_ci" if not cmdb and not service_id else "")
                + ") — hold."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    # Open non-P1 capacity/backlog work (e.g. AML queue) → hold.
    if state in {"new", "in progress", "on hold"} and not pri_critical:
        return {
            "decision": _ok("hold"),
            "confidence_0_1": 0.88,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"Open {facts.get('priority') or 'non-P1'} incident "
                f"{facts.get('incident_number')} still in progress — hold."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    return {
        "decision": _ok(default),
        "confidence_0_1": 0.5,
        "evidence_fields": evidence_fields or ["incident_number"],
        "reasoning_one_line": "Incident present but route ambiguous — default human_review.",
        "resolver": "deterministic",
        "facts": facts,
    }


def resolve_claims_decision(
    profile: Dict[str, Any],
    facts: Dict[str, Any],
) -> Dict[str, Any]:
    """Lock pay|deny|hold|human_review from claim / CSNP facts."""
    playbook = profile.get("playbook") or {}
    routes = [str(r).strip().lower() for r in (playbook.get("routes") or []) if str(r).strip()]
    if not routes:
        routes = ["pay", "deny", "hold", "human_review"]
    default = str(playbook.get("default_route") or "human_review").strip().lower()
    if default not in routes:
        default = "human_review" if "human_review" in routes else routes[-1]

    schema = profile.get("decision_schema") or {}
    thr = schema.get("human_review_if_confidence_below")
    try:
        thr_f = float(thr) if thr is not None else None
    except (TypeError, ValueError):
        thr_f = None

    claim_found = bool(facts.get("claim_row_found") or facts.get("claim_status"))
    status = _norm(facts.get("claim_status")).lower()
    plan_id = _norm(facts.get("plan_id"))
    dx = _norm(facts.get("diagnosis_code"))
    chronic = facts.get("chronic")
    denial = _norm(facts.get("denial_reason"))

    evidence_fields: List[str] = []
    for key in ("claim_id", "member_id", "plan_id", "claim_status", "diagnosis_code"):
        if facts.get(key):
            evidence_fields.append(key)
    if facts.get("chronic") is not None:
        evidence_fields.append("chronic")
    if denial:
        evidence_fields.append("denial_reason")

    def _ok(route: str) -> str:
        return route if route in routes else default

    # Fail closed: no claim evidence → human_review
    if not claim_found and not status:
        return {
            "decision": _ok("human_review"),
            "confidence_0_1": 0.35,
            "evidence_fields": evidence_fields or ["none"],
            "reasoning_one_line": "Exact claim row missing from evidence — fail closed to human_review.",
            "resolver": "deterministic",
            "facts": facts,
        }

    if status in _DENIED:
        if denial or "denial_reason" in evidence_fields:
            return {
                "decision": _ok("deny"),
                "confidence_0_1": 0.92,
                "evidence_fields": evidence_fields,
                "reasoning_one_line": f"Claim status Denied"
                + (f" ({denial})" if denial else "")
                + ".",
                "resolver": "deterministic",
                "facts": facts,
            }
        return {
            "decision": _ok("human_review"),
            "confidence_0_1": 0.55,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": "Claim is Denied but denial_reason is missing — human_review.",
            "resolver": "deterministic",
            "facts": facts,
        }

    if status in _HOLD_STATUS:
        return {
            "decision": _ok("hold"),
            "confidence_0_1": 0.9,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": f"Claim status is {facts.get('claim_status')} — hold pending review.",
            "resolver": "deterministic",
            "facts": facts,
        }

    # CSNP chronic alignment (Databricks + Cost of Care demos)
    if _is_csnp_plan(plan_id):
        if chronic is False:
            return {
                "decision": _ok("hold"),
                "confidence_0_1": 0.95,
                "evidence_fields": evidence_fields,
                "reasoning_one_line": (
                    f"Plan {plan_id} is CSNP but diagnosis {dx or 'n/a'} is not chronic — hold."
                ),
                "resolver": "deterministic",
                "facts": facts,
            }
        if chronic is True and status in _PAID:
            return {
                "decision": _ok("pay"),
                "confidence_0_1": 0.96,
                "evidence_fields": evidence_fields,
                "reasoning_one_line": (
                    f"CSNP plan {plan_id} with chronic diagnosis {dx} and status "
                    f"{facts.get('claim_status')} — pay."
                ),
                "resolver": "deterministic",
                "facts": facts,
            }
        if chronic is None and status in _PAID:
            # Status paid but chronic unknown → hold, not human_review (more specific rule)
            return {
                "decision": _ok("hold"),
                "confidence_0_1": 0.7,
                "evidence_fields": evidence_fields,
                "reasoning_one_line": (
                    f"CSNP plan {plan_id} lacks chronic-alignment evidence for {dx or 'diagnosis'} — hold."
                ),
                "resolver": "deterministic",
                "facts": facts,
            }

    if status in _PAID:
        return {
            "decision": _ok("pay"),
            "confidence_0_1": 0.9,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": f"Claim status is {facts.get('claim_status')} — pay.",
            "resolver": "deterministic",
            "facts": facts,
        }

    # Incomplete structured status with claim id present
    decision = _ok(default)
    confidence = 0.45
    if thr_f is not None and confidence < thr_f and "human_review" in routes:
        decision = "human_review"
    return {
        "decision": decision,
        "confidence_0_1": confidence,
        "evidence_fields": evidence_fields or ["claim_id"],
        "reasoning_one_line": "Claim identifiers present but status incomplete — default route applied.",
        "resolver": "deterministic",
        "facts": facts,
    }


def resolve_decision(
    profile: Dict[str, Any],
    facts: Dict[str, Any],
) -> Dict[str, Any]:
    """Dispatch to the domain pack resolver for this profile + facts."""
    from app.services.context.packs import resolve_decision_pack

    pack = resolve_decision_pack(profile or {}, facts=facts)
    resolved = pack.resolve(profile or {}, facts or {})
    if isinstance(resolved, dict):
        resolved = dict(resolved)
        resolved.setdefault("domain_pack", pack.id)
    return resolved


_DECISION_BLOCK_RE = re.compile(
    r"(?:^|\n)##\s*DECISION\b.*?(?=\n##\s+[A-Z]|\Z)",
    re.I | re.S,
)


def format_decision_block(resolved: Dict[str, Any]) -> str:
    fields = resolved.get("evidence_fields") or []
    if isinstance(fields, list):
        fields_s = ", ".join(str(f) for f in fields)
    else:
        fields_s = str(fields)
    return (
        "## DECISION\n"
        f"- decision: {resolved.get('decision')}\n"
        f"- confidence_0_1: {resolved.get('confidence_0_1')}\n"
        f"- evidence_fields: {fields_s}\n"
        f"- reasoning_one_line: {resolved.get('reasoning_one_line')}\n"
        f"- resolver: deterministic\n"
    )


def apply_decision_to_answer(answer: str, resolved: Dict[str, Any]) -> str:
    """Replace or append the locked ## DECISION block."""
    block = format_decision_block(resolved)
    text = answer or ""
    if _DECISION_BLOCK_RE.search(text):
        return _DECISION_BLOCK_RE.sub("\n\n" + block.strip() + "\n", text).strip() + "\n"
    return (text.rstrip() + "\n\n" + block).strip() + "\n"


def lock_context_decision(
    profile: Dict[str, Any],
    *,
    query: str,
    answer: str,
    entities: Optional[List[Dict[str, Any]]] = None,
    entity_rows: Optional[List[Dict[str, Any]]] = None,
    weave_domain: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Extract domain facts via the matched pack, then lock ## DECISION."""
    from app.services.context.packs import resolve_decision_pack

    profile_for_pack = dict(profile or {})
    if weave_domain and not profile_for_pack.get("weave_domain"):
        profile_for_pack["weave_domain"] = weave_domain

    pack = resolve_decision_pack(profile_for_pack, query=query or "")
    facts = pack.extract_facts(
        query=query,
        entities=entities,
        entity_rows=entity_rows,
        answer=answer,
    )
    resolved = pack.resolve(profile_for_pack, facts or {})
    if isinstance(resolved, dict):
        resolved = dict(resolved)
        resolved["domain_pack"] = pack.id
    return apply_decision_to_answer(answer, resolved), resolved

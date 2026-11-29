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
    playbook = profile.get("playbook") or {}
    routes = {str(r).strip().lower() for r in (playbook.get("routes") or []) if str(r).strip()}
    itsm_markers = {"escalate", "auto_resolve", "reassign"}
    if routes & itsm_markers:
        return True
    purpose = _norm(profile.get("purpose")).lower()
    name = _norm(profile.get("name")).lower()
    return "servicenow" in purpose or "incident" in purpose or "itsm" in name or "servicenow" in name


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
        "close_code": None,
        "hold_reason": None,
        "made_sla": None,
        "assignment_group": None,
        "incident_row_found": False,
        "sources": [],
    }

    q = query or ""
    for m in re.finditer(r"\b(INC\d{5,})\b", q, re.I):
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
            major = _row_get(row, "major_incident")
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
            facts["close_code"] = facts["close_code"] or _norm(_row_get(row, "close_code"))
            facts["hold_reason"] = facts["hold_reason"] or _norm(_row_get(row, "hold_reason"))
            facts["made_sla"] = facts["made_sla"] or _norm(_row_get(row, "made_sla"))
            facts["assignment_group"] = facts["assignment_group"] or _norm(
                _row_get(row, "assignment_group", "assignment_group_id")
            )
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
        "close_code",
        "hold_reason",
        "made_sla",
        "assignment_group",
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
    pri_critical = priority.startswith("1") or priority.upper().startswith("P1")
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

    if state in {"resolved", "closed"} and close_code and change_id:
        return {
            "decision": _ok("auto_resolve"),
            "confidence_0_1": 0.94,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"Incident {facts.get('incident_number')} is {facts.get('state')} with "
                f"close_code and change {change_id} — auto_resolve."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if state in {"on hold"} or (state in {"new", "in progress"} and not cmdb):
        return {
            "decision": _ok("hold"),
            "confidence_0_1": 0.91,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"Incident {facts.get('incident_number')} is hold-eligible "
                f"({facts.get('state')}"
                + (f"; {hold_reason}" if hold_reason else "")
                + ("; missing cmdb_ci" if not cmdb else "")
                + ") — hold."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if pri_critical and state in {"new", "in progress"} and (major or esc_level >= 1 or made_sla == "false"):
        return {
            "decision": _ok("escalate"),
            "confidence_0_1": 0.95,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": (
                f"P1 incident {facts.get('incident_number')} open with "
                f"major/escalation/SLA risk — escalate."
            ),
            "resolver": "deterministic",
            "facts": facts,
        }

    if pri_critical and state in {"new", "in progress"}:
        return {
            "decision": _ok("escalate"),
            "confidence_0_1": 0.8,
            "evidence_fields": evidence_fields,
            "reasoning_one_line": f"Open P1 incident {facts.get('incident_number')} — escalate.",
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


def resolve_decision(
    profile: Dict[str, Any],
    facts: Dict[str, Any],
) -> Dict[str, Any]:
    """Return a locked decision dict from profile playbook + structured facts."""
    if _is_itsm_playbook(profile) or facts.get("incident_row_found") or facts.get("incident_number"):
        # Prefer ITSM when profile or facts look like ServiceNow incidents.
        if _is_itsm_playbook(profile) or (
            facts.get("incident_number") and not facts.get("claim_id")
        ):
            return resolve_itsm_decision(profile, facts)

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
) -> Tuple[str, Dict[str, Any]]:
    if _is_itsm_playbook(profile) or re.search(r"\bINC\d{5,}\b", query or "", re.I):
        facts = extract_incident_facts(
            query=query,
            entities=entities,
            entity_rows=entity_rows,
            answer=answer,
        )
    else:
        facts = extract_adjudication_facts(
            query=query,
            entities=entities,
            entity_rows=entity_rows,
            answer=answer,
        )
    resolved = resolve_decision(profile, facts)
    return apply_decision_to_answer(answer, resolved), resolved

"""Registry: weave domain / playbook → DecisionPack (claims, ITSM, fail-closed)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.services.context.packs.base import (
    DecisionPack,
    normalize_domain_key,
    playbook_routes,
    profile_haystack,
)

# ---------------------------------------------------------------------------
# Lazy extract/resolve wrappers (avoid circular import with decision.py)
# ---------------------------------------------------------------------------


def _extract_claims(**kwargs: Any) -> Dict[str, Any]:
    from app.services.context.decision import extract_adjudication_facts

    return extract_adjudication_facts(**kwargs)


def _resolve_claims(profile: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    from app.services.context.decision import resolve_claims_decision

    return resolve_claims_decision(profile, facts)


def _extract_itsm(**kwargs: Any) -> Dict[str, Any]:
    from app.services.context.decision import extract_incident_facts

    return extract_incident_facts(**kwargs)


def _resolve_itsm(profile: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    from app.services.context.decision import resolve_itsm_decision

    return resolve_itsm_decision(profile, facts)


def _extract_empty(**_kwargs: Any) -> Dict[str, Any]:
    return {}


def _resolve_fail_closed(profile: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "decision": "human_review",
        "confidence_0_1": 0.3,
        "evidence_fields": ["none"],
        "reasoning_one_line": (
            "No domain pack matched this context (unknown weave domain) — "
            "fail closed to human_review."
        ),
        "resolver": "deterministic",
        "facts": facts or {},
    }


CLAIMS_PACK = DecisionPack(
    id="claims",
    label="Insurance / Claims adjudication",
    routes=("pay", "deny", "hold", "human_review"),
    default_route="human_review",
    aliases=frozenset(
        {
            "claims",
            "insurance_claims",
            "insurance",
            "healthcare_cost_of_care",
            "cost_of_care",
            "csnp",
            "healthcare",
        }
    ),
    profile_tokens=frozenset(
        {
            "claim",
            "claims",
            "adjudicat",
            "csnp",
            "cost of care",
            "insurance",
            "member_id",
            "pay/deny",
        }
    ),
    route_markers=frozenset({"pay", "deny"}),
    extract_facts=_extract_claims,
    resolve=_resolve_claims,
)

ITSM_PACK = DecisionPack(
    id="itsm",
    label="ITSM / ITOPS incident routing",
    routes=("escalate", "hold", "auto_resolve", "human_review"),
    default_route="human_review",
    aliases=frozenset(
        {
            "itsm",
            "itsm_servicenow",
            "servicenow",
            "itops",
            "itops_bfsi",
            "bfsi",
            "enterprise",
            "cmdb",
            "incident",
        }
    ),
    profile_tokens=frozenset(
        {
            "servicenow",
            "incident",
            "itsm",
            "itops",
            "bfsi",
            "cmdb",
            "escalation",
            "upi",
            "core banking",
            "card switch",
        }
    ),
    route_markers=frozenset({"escalate", "auto_resolve", "reassign"}),
    extract_facts=_extract_itsm,
    resolve=_resolve_itsm,
)

FAIL_CLOSED_PACK = DecisionPack(
    id="fail_closed",
    label="Unknown domain — fail closed",
    routes=("human_review",),
    default_route="human_review",
    aliases=frozenset(),
    profile_tokens=frozenset(),
    route_markers=frozenset(),
    extract_facts=_extract_empty,
    resolve=_resolve_fail_closed,
)

_PACKS: List[DecisionPack] = [ITSM_PACK, CLAIMS_PACK]
_BY_ID: Dict[str, DecisionPack] = {
    CLAIMS_PACK.id: CLAIMS_PACK,
    ITSM_PACK.id: ITSM_PACK,
    FAIL_CLOSED_PACK.id: FAIL_CLOSED_PACK,
}

# Alias → pack id (weave_domain, fabric tags, ingestion pack ids).
_ALIAS_TO_ID: Dict[str, str] = {}
for _pack in _PACKS:
    _ALIAS_TO_ID[_pack.id] = _pack.id
    for _alias in _pack.aliases:
        _ALIAS_TO_ID[normalize_domain_key(_alias)] = _pack.id


_INC_RE = re.compile(r"\bINC[_-]?\d+\b", re.I)
_CLM_RE = re.compile(r"\bCLM[-_]?\d+\b", re.I)


def all_decision_packs() -> List[DecisionPack]:
    return list(_PACKS) + [FAIL_CLOSED_PACK]


def get_decision_pack(pack_id: str) -> Optional[DecisionPack]:
    key = normalize_domain_key(pack_id)
    resolved = _ALIAS_TO_ID.get(key) or key
    return _BY_ID.get(resolved)


def _explicit_pack_id(profile: Dict[str, Any]) -> Optional[str]:
    for key in ("domain_pack", "decision_pack"):
        raw = profile.get(key)
        if raw:
            return normalize_domain_key(str(raw))
    playbook = profile.get("playbook") or {}
    raw = playbook.get("domain_pack") or playbook.get("decision_pack")
    if raw:
        return normalize_domain_key(str(raw))
    for key in ("weave_domain", "fabric_kind"):
        raw = profile.get(key)
        if raw:
            return normalize_domain_key(str(raw))
    return None


def _pack_from_routes(profile: Dict[str, Any]) -> Optional[DecisionPack]:
    routes = set(playbook_routes(profile))
    if not routes:
        return None
    # Prefer ITSM markers when present (even if UI left pay/deny too).
    if routes & ITSM_PACK.route_markers:
        return ITSM_PACK
    if routes & CLAIMS_PACK.route_markers and not (routes <= {"hold", "human_review"}):
        return CLAIMS_PACK
    return None


def _pack_from_tokens(profile: Dict[str, Any]) -> Optional[DecisionPack]:
    hay = profile_haystack(profile)
    if not hay.strip():
        return None
    for pack in _PACKS:
        if any(token in hay for token in pack.profile_tokens):
            return pack
    return None


def _pack_from_query(query: str) -> Optional[DecisionPack]:
    q = query or ""
    if _INC_RE.search(q):
        return ITSM_PACK
    if _CLM_RE.search(q):
        return CLAIMS_PACK
    return None


def _pack_from_facts(facts: Optional[Dict[str, Any]]) -> Optional[DecisionPack]:
    if not facts:
        return None
    if facts.get("incident_row_found") or facts.get("incident_number"):
        if not facts.get("claim_id"):
            return ITSM_PACK
    if facts.get("claim_row_found") or facts.get("claim_id") or facts.get("claim_status"):
        return CLAIMS_PACK
    return None


def resolve_decision_pack(
    profile: Dict[str, Any],
    *,
    query: str = "",
    facts: Optional[Dict[str, Any]] = None,
) -> DecisionPack:
    """Pick the adjudicator for this context.

    Precedence:
      1. explicit ``domain_pack`` / mapped ``weave_domain``
      2. name / purpose / fabric tokens (beats stale UI route defaults)
      3. structured facts (when already extracted)
      4. query id heuristics (INC_* / CLM_*)
      5. playbook route markers
      6. fail closed
    """
    profile = profile or {}

    explicit = _explicit_pack_id(profile)
    if explicit:
        pack = get_decision_pack(explicit)
        if pack and pack.id != FAIL_CLOSED_PACK.id:
            return pack
        # Unknown explicit domain → soft match, else fail closed (do not guess claims).
        if explicit not in {"", "general", "generic", "research"}:
            soft = (
                _pack_from_tokens(profile)
                or _pack_from_facts(facts)
                or _pack_from_query(query)
                or _pack_from_routes(profile)
            )
            return soft or FAIL_CLOSED_PACK

    for candidate in (
        _pack_from_tokens(profile),
        _pack_from_facts(facts),
        _pack_from_query(query),
        _pack_from_routes(profile),
    ):
        if candidate is not None:
            return candidate

    return FAIL_CLOSED_PACK


def looks_like_itsm_profile(
    *,
    name: str = "",
    purpose: str = "",
    fabric_name: str = "",
    weave_domain: str = "",
) -> bool:
    """Seed ITSM routes on create — same signals as pack resolution."""
    profile = {
        "name": name,
        "purpose": purpose,
        "fabric_name": fabric_name,
        "weave_domain": weave_domain,
    }
    return resolve_decision_pack(profile).id == ITSM_PACK.id


def looks_like_claims_profile(
    *,
    name: str = "",
    purpose: str = "",
    fabric_name: str = "",
    weave_domain: str = "",
) -> bool:
    profile = {
        "name": name,
        "purpose": purpose,
        "fabric_name": fabric_name,
        "weave_domain": weave_domain,
    }
    return resolve_decision_pack(profile).id == CLAIMS_PACK.id

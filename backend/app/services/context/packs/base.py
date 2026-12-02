"""Decision domain packs — modular extract + resolve for Context Layer locking."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


ExtractFactsFn = Callable[..., Dict[str, Any]]
ResolveFn = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]


@dataclass(frozen=True)
class DecisionPack:
    """One adjudicator for a business domain (claims, ITSM/ITOPS, …)."""

    id: str
    label: str
    routes: Tuple[str, ...]
    default_route: str = "human_review"
    # weave_domain / fabric tags / pack ids that select this pack.
    aliases: frozenset = field(default_factory=frozenset)
    # Tokens matched against profile name/purpose/fabric_name.
    profile_tokens: frozenset = field(default_factory=frozenset)
    # Playbook routes that strongly imply this pack.
    route_markers: frozenset = field(default_factory=frozenset)
    extract_facts: ExtractFactsFn = field(repr=False, compare=False, default=lambda **_: {})
    resolve: ResolveFn = field(
        repr=False,
        compare=False,
        default=lambda _profile, facts: {
            "decision": "human_review",
            "confidence_0_1": 0.3,
            "evidence_fields": ["none"],
            "reasoning_one_line": "No resolver bound for this domain pack — fail closed.",
            "resolver": "deterministic",
            "facts": facts or {},
        },
    )

    def playbook_defaults(self) -> Dict[str, Any]:
        return {
            "routes": list(self.routes),
            "default_route": self.default_route,
            "notes": "",
        }

    def decision_schema_defaults(self) -> Dict[str, Any]:
        return {
            "keys": ["decision", "confidence_0_1", "evidence_fields", "reasoning_one_line"],
            "decisions": list(self.routes),
            "human_review_if_confidence_below": 0.7,
            "require_evidence": True,
        }


def normalize_domain_key(raw: Optional[str]) -> str:
    return str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")


def profile_haystack(profile: Dict[str, Any]) -> str:
    parts = [
        profile.get("name"),
        profile.get("purpose"),
        profile.get("fabric_name"),
        profile.get("domain_pack"),
        profile.get("decision_pack"),
        profile.get("weave_domain"),
        profile.get("fabric_kind"),
    ]
    playbook = profile.get("playbook") or {}
    parts.append(playbook.get("notes"))
    parts.append(playbook.get("domain_pack"))
    return " ".join(_norm_token(p) for p in parts if p not in (None, ""))


def _norm_token(value: Any) -> str:
    return str(value or "").strip().lower()


def playbook_routes(profile: Dict[str, Any]) -> List[str]:
    playbook = profile.get("playbook") or {}
    return [str(r).strip().lower() for r in (playbook.get("routes") or []) if str(r).strip()]

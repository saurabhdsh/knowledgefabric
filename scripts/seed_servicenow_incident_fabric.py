#!/usr/bin/env python3
"""Create the ServiceNow Incident Operations fabric + ontology + Context Layer.

Works against local Docker or Azure:

  python scripts/seed_servicenow_incident_fabric.py
  python scripts/seed_servicenow_incident_fabric.py --base-url https://cuweave.com
  python scripts/seed_servicenow_incident_fabric.py --username Saurabh --password admin123
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional


def _request(
    method: str,
    url: str,
    *,
    token: Optional[str] = None,
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 600,
) -> Dict[str, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url} -> {exc.code}: {detail}") from exc


def login(base: str, username: str, password: str) -> str:
    payload = _request(
        "POST",
        f"{base}/api/v1/auth/login",
        body={"username": username, "password": password},
        timeout=60,
    )
    token = (payload.get("data") or {}).get("access_token") or payload.get("access_token")
    if not token:
        raise RuntimeError(f"Login failed: {payload}")
    return token


def wait_job(base: str, token: str, job_id: str, timeout_s: int = 900) -> Dict[str, Any]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        payload = _request("GET", f"{base}/api/v1/platform/jobs/{job_id}", token=token, timeout=60)
        job = payload.get("data") or {}
        status = str(job.get("status") or "").lower()
        print(f"  job {job_id}: {status} ({job.get('progress_percent')}%)")
        if status in ("ready", "completed", "success"):
            return job
        if status in ("failed", "error"):
            raise RuntimeError(f"Job failed: {job}")
        time.sleep(5)
    raise TimeoutError(f"Job {job_id} timed out")


def latest_version(base: str, token: str, project_id: str) -> Optional[str]:
    payload = _request(
        "GET",
        f"{base}/api/v1/ontology/projects/{project_id}/versions",
        token=token,
        timeout=60,
    )
    versions = payload.get("data") or []
    if not versions:
        return None
    versions = sorted(versions, key=lambda v: str(v.get("created_at") or ""), reverse=True)
    return versions[0].get("id")


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed ServiceNow Incident Operations fabric")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--username", default="Saurabh")
    parser.add_argument("--password", default="admin123")
    parser.add_argument(
        "--with-graph",
        action="store_true",
        help="Approve ontology AND wait for canonical graph build (slow on large fabrics).",
    )
    parser.add_argument(
        "--skip-graph",
        action="store_true",
        help="Deprecated alias: graph is skipped by default; use --with-graph to enable.",
    )
    parser.add_argument("--skip-context", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    build_graph = bool(args.with_graph) and not bool(args.skip_graph)

    # Import template from repo (works when run from Knowledge-Fabric root)
    sys.path.insert(0, "backend")
    from app.services.servicenow_incident_seed import (  # noqa: E402
        HERO_P1_ESCALATE,
        HERO_P1_RESOLVED,
        HERO_P3_HOLD,
        itsm_context_profile_template,
    )

    print(f"Logging in to {base} as {args.username}...")
    token = login(base, args.username, args.password)

    print("Creating ServiceNow Incident Operations fabric (~420 incidents)...")
    created = _request(
        "POST",
        f"{base}/api/v1/knowledge/create-servicenow-incident-fabric",
        token=token,
        body={},
        timeout=900,
    )
    if not created.get("success"):
        raise RuntimeError(created)
    data = created.get("data") or {}
    fabric_id = data.get("fabric_id") or data.get("source_id")
    project_id = data.get("ontology_project_id")
    fabric_name = data.get("fabric_name") or "ServiceNow Incident Operations"
    print(json.dumps(data, indent=2))

    print("Waiting for ontology discovery...")
    jobs_payload = _request(
        "GET",
        f"{base}/api/v1/platform/fabrics/{fabric_id}/jobs",
        token=token,
        timeout=60,
    )
    jobs = jobs_payload.get("data") or []
    discovery_jobs = [j for j in jobs if j.get("job_type") == "ontology_discovery"]
    if not discovery_jobs:
        trig = _request(
            "POST",
            f"{base}/api/v1/platform/fabrics/{fabric_id}/discover-ontology?use_llm=true",
            token=token,
            timeout=60,
        )
        job_id = (trig.get("data") or {}).get("job_id")
        if job_id:
            wait_job(base, token, job_id)
    else:
        wait_job(base, token, discovery_jobs[0]["id"])

    fab = _request("GET", f"{base}/api/v1/knowledge/{fabric_id}", token=token, timeout=60)
    fabric = fab.get("data") or {}
    project_id = fabric.get("ontology_project_id") or project_id
    if not project_id:
        raise RuntimeError("No ontology_project_id on fabric after discovery")

    version_id = latest_version(base, token, project_id)
    if not version_id:
        raise RuntimeError(f"No ontology version found for project {project_id}")
    print(f"Approving ontology version {version_id}...")
    if not build_graph:
        print("Skipping canonical graph build by default (use --with-graph to enable).")
    approved = _request(
        "POST",
        f"{base}/api/v1/graph/ontology/versions/{version_id}/approve",
        token=token,
        body={"approved_by": "servicenow_incident_seed", "trigger_graph_build": build_graph},
        timeout=120,
    )
    print(json.dumps(approved.get("data") or approved, indent=2))
    graph_job = (approved.get("data") or {}).get("graph_build_job_id")
    if graph_job and build_graph:
        print("Waiting for graph build...")
        wait_job(base, token, graph_job)

    context_id = None
    if not args.skip_context:
        print("Creating + publishing ITSM Context Layer profile...")
        template = itsm_context_profile_template(
            fabric_id=fabric_id,
            fabric_name=fabric_name,
            ontology_project_id=project_id,
            ontology_version_id=version_id,
        )
        created_ctx = _request(
            "POST",
            f"{base}/api/v1/agent/context-profiles",
            token=token,
            body=template,
            timeout=60,
        )
        profile = created_ctx.get("data") or {}
        context_id = profile.get("id")
        if not context_id:
            raise RuntimeError(f"Context create failed: {created_ctx}")
        published = _request(
            "POST",
            f"{base}/api/v1/agent/context-profiles/{context_id}/publish",
            token=token,
            body={},
            timeout=60,
        )
        print(json.dumps(published.get("data") or published, indent=2))

    print("\nDone.")
    print(f"  Fabric ID  : {fabric_id}")
    print(f"  Project    : {project_id}")
    print(f"  Version    : {version_id}")
    if context_id:
        print(f"  Context ID : {context_id}")
    print(f"  Heroes     : escalate={HERO_P1_ESCALATE} auto_resolve={HERO_P1_RESOLVED} hold={HERO_P3_HOLD}")
    print("  Open Catalog / Ontology / Knowledge Graph / Ask (Context Layer) to demo.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise

"""Background job worker and handlers."""
from __future__ import annotations

import logging
import threading
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.services.platform.fabric_store import fabric_store
from app.services.platform.job_service import job_service
from app.services.ontology.ontology_access import register_project_owner

logger = logging.getLogger(__name__)


class JobWorker:
    def __init__(self) -> None:
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    def start(self) -> None:
        if not settings.ENABLE_JOB_WORKER or self._thread:
            return
        self._thread = threading.Thread(target=self._loop, name="weave-job-worker", daemon=True)
        self._thread.start()
        logger.info("Job worker started")

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            job = job_service.claim_next()
            if not job:
                time.sleep(settings.JOB_POLL_INTERVAL_SECONDS)
                continue
            try:
                self._dispatch(job)
            except Exception as exc:
                logger.exception("Job %s failed: %s", job["id"], exc)
                job_service.update(
                    job["id"],
                    status="failed",
                    error_payload={"message": str(exc)},
                )

    def _dispatch(self, job: Dict[str, Any]) -> None:
        handlers = {
            "ontology_discovery": self._handle_ontology_discovery,
            "graph_build": self._handle_graph_build,
            "graph_export": self._handle_graph_export,
            "codebase_analysis": self._handle_codebase_analysis,
            "embedding_reindex": self._handle_embedding_reindex,
        }
        handler = handlers.get(job["job_type"])
        if not handler:
            job_service.update(job["id"], status="failed", error_payload={"message": "Unknown job type"})
            return
        handler(job)

    def _handle_ontology_discovery(self, job: Dict[str, Any]) -> None:
        from app.services.ontology.discovery_orchestrator import DiscoveryOrchestrator
        from app.services.ontology.ontology_db_repository import ontology_db_repository
        from app.services.ontology.schema_analyzer import schema_analyzer

        config = job.get("config") or {}
        fabric_id = job.get("fabric_id")
        project_id = config.get("project_id") or f"proj_{uuid.uuid4().hex[:12]}"
        project_name = config.get("project_name") or f"Fabric {fabric_id}"
        # Always ensure the project row exists — callers often pre-assign project_id
        # on the fabric before enqueueing, which previously skipped ensure_project
        # and caused ontology_versions FK failures.
        ontology_db_repository.ensure_project(
            project_id,
            name=project_name,
            fabric_id=fabric_id,
        )
        fabric = fabric_store.get(fabric_id) if fabric_id else None
        register_project_owner(
            project_id,
            project_name,
            owner_id=fabric.get("owner_id") if fabric else None,
        )
        job_service.update(job["id"], progress_percent=10.0)

        schema_profile = config.get("schema_profile")
        if not schema_profile and fabric_id:
            fabric = fabric_store.get(fabric_id)
            # build_profile_from_fabric prefers the full measured table-store profile
            # (Phase 2), then falls back to thinned connection_info.
            schema_profile = schema_analyzer.build_profile_from_fabric(fabric)

        run_id = ontology_db_repository.create_discovery_run(project_id, config)
        job_service.update(job["id"], progress_percent=20.0, result={"run_id": run_id})

        def _on_progress(percent: float, _message: str = "") -> None:
            shown = max(0.0, min(99.0, float(percent)))
            job_service.update(job["id"], progress_percent=shown, result={"run_id": run_id})

        orchestrator = DiscoveryOrchestrator()
        if schema_profile:
            version_id = orchestrator.run_schema_discovery(
                run_id=run_id,
                project_id=project_id,
                schema_profile=schema_profile,
                fabric_id=fabric_id,
                on_progress=_on_progress,
            )
        else:
            from app.services.ontology.fabric_artifact_bridge import (
                artifact_paths_for_discovery,
                resolve_artifacts_for_fabric,
            )

            artifact_ids = config.get("artifact_ids") or []
            if not artifact_ids and fabric_id:
                bridged = resolve_artifacts_for_fabric(fabric_id, project_id)
                artifact_ids = artifact_paths_for_discovery(bridged)
            version_id = orchestrator.run_discovery(
                run_id=run_id,
                project_id=project_id,
                artifact_ids=artifact_ids,
                use_llm=config.get("use_llm", True),
                on_progress=_on_progress,
            )

        if not version_id:
            job_service.update(job["id"], status="failed", error_payload={"message": "Discovery failed"})
            return

        if fabric_id:
            fabric_store.link_ontology(fabric_id, project_id)
        job_service.update(
            job["id"],
            status="ready",
            progress_percent=100.0,
            result={"run_id": run_id, "version_id": version_id, "project_id": project_id},
        )

    def _handle_graph_build(self, job: Dict[str, Any]) -> None:
        from app.services.graph.graph_materialization_service import graph_materialization_service

        config = job.get("config") or {}
        fabric_id = job.get("fabric_id")
        version_id = config.get("ontology_version_id")
        if not fabric_id or not version_id:
            job_service.update(job["id"], status="failed", error_payload={"message": "Missing fabric or version"})
            return

        job_service.update(job["id"], progress_percent=30.0)

        def _on_progress(pct: float, _message: str) -> None:
            job_service.update(job["id"], progress_percent=min(float(pct), 99.0))

        result = graph_materialization_service.materialize(
            fabric_id=fabric_id,
            ontology_version_id=version_id,
            storage_backend=config.get("storage_backend") or settings.GRAPH_STORAGE_BACKEND,
            on_progress=_on_progress,
        )
        job_service.update(job["id"], status="ready", progress_percent=100.0, result=result)

    def _handle_graph_export(self, job: Dict[str, Any]) -> None:
        from app.services.graph.adapters.neo4j_adapter import neo4j_adapter
        from app.services.graph.adapters.rdf_adapter import rdf_adapter

        config = job.get("config") or {}
        fabric_id = job.get("fabric_id")
        version_id = config.get("ontology_version_id")
        targets = config.get("targets") or ["rdf"]
        exports: Dict[str, Any] = {}
        if "neo4j" in targets:
            exports["neo4j"] = neo4j_adapter.export_fabric_graph(fabric_id, version_id)
        if "rdf" in targets or "stardog" in targets:
            exports["rdf"] = rdf_adapter.export_fabric_graph(fabric_id, version_id)
            if "stardog" in targets:
                exports["stardog"] = rdf_adapter.push_to_stardog(fabric_id, version_id)
        job_service.update(job["id"], status="ready", progress_percent=100.0, result=exports)

    def _handle_embedding_reindex(self, job: Dict[str, Any]) -> None:
        from app.services.platform.reindex import reindex_fabrics

        config = job.get("config") or {}
        last = {"pct": -1.0}

        def on_progress(pct: float, _message: str) -> None:
            if pct - last["pct"] >= 1.0:
                last["pct"] = pct
                job_service.update(job["id"], progress_percent=min(pct, 99.0))

        summary = reindex_fabrics(
            config.get("fabric_ids") or None,
            include_orphans=bool(config.get("include_orphans", False)),
            purge_legacy=bool(config.get("purge_legacy", False)),
            progress=on_progress,
        )
        failed = summary.get("failed") or []
        job_service.update(
            job["id"],
            status="failed" if failed else "ready",
            progress_percent=100.0,
            result={k: v for k, v in summary.items() if k != "results"},
            error_payload={"message": f"{len(failed)} fabric(s) failed to re-index"} if failed else None,
        )

    def _handle_codebase_analysis(self, job: Dict[str, Any]) -> None:
        from app.api.v1.endpoints import knowledge as knowledge_endpoints
        from app.services.codebase.pipeline import run_codebase_pipeline

        fabric_id = job.get("fabric_id")
        config = dict(job.get("config") or {})
        progress_id = config.get("progress_id")
        config["job_id"] = job["id"]

        def _scrub_secrets() -> None:
            try:
                with __import__("app.db.session", fromlist=["db_session"]).db_session() as session:
                    from app.db.models import FabricJobRecord

                    row = session.get(FabricJobRecord, job["id"])
                    if not row:
                        return
                    cfg = dict(row.config or {})
                    for key in ("pat", "ssh_private_key", "password", "token"):
                        cfg.pop(key, None)
                    row.config = cfg
            except Exception:
                logger.debug("Failed scrubbing codebase job secrets", exc_info=True)

        def on_progress(pct: float, message: str, extra: Optional[Dict[str, Any]] = None) -> None:
            job_service.update(job["id"], progress_percent=pct)
            if not progress_id:
                return
            stage = (extra or {}).get("stage") or "running"
            knowledge_endpoints.progress_store[progress_id] = {
                "status": "completed" if pct >= 100 else "processing",
                "progress": pct,
                "message": message,
                "stage": stage,
                "fabric_id": fabric_id,
                "job_id": job["id"],
                **(extra or {}),
            }

        if not fabric_id:
            job_service.update(job["id"], status="failed", error_payload={"message": "Missing fabric_id"})
            _scrub_secrets()
            return

        try:
            on_progress(5.0, "Starting codebase analysis", {"stage": "start"})
            result = run_codebase_pipeline(fabric_id, config, progress=on_progress)
            job_service.update(
                job["id"],
                status="ready",
                progress_percent=100.0,
                result=result,
            )
            if progress_id:
                knowledge_endpoints.progress_store[progress_id] = {
                    "status": "completed",
                    "progress": 100,
                    "message": "Codebase fabric ready",
                    "stage": "done",
                    "fabric_id": fabric_id,
                    "job_id": job["id"],
                    "result": result,
                }
        except Exception as exc:
            logger.exception("Codebase analysis failed for %s", fabric_id)
            fabric = fabric_store.get(fabric_id)
            if fabric:
                fabric["status"] = "failed"
                fabric["model_status"] = "failed"
                fabric["error"] = str(exc)
                fabric_store.save(fabric)
            job_service.update(
                job["id"],
                status="failed",
                error_payload={"message": str(exc)},
            )
            if progress_id:
                knowledge_endpoints.progress_store[progress_id] = {
                    "status": "error",
                    "progress": 0,
                    "message": str(exc),
                    "stage": "error",
                    "fabric_id": fabric_id,
                    "job_id": job["id"],
                }
        finally:
            _scrub_secrets()


job_worker = JobWorker()

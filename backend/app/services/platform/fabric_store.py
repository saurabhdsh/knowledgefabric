"""Durable fabric metadata store (PostgreSQL/SQLite with JSON import and backup)."""
from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.user_context import get_current_user_id
from app.db.models import (
    DeletedFabricRecord, FabricRecord, GraphBuildRunRecord, GraphEdgeRecord,
    GraphNodeRecord, UserRecord,
)
from app.db.session import db_session, get_session_factory, init_db
from app.services.auth_service import auth_service
from app.services.enterprise.ops import AccessDenied, can_view_fabric
from app.utils.json_sanitize import sanitize_for_json

logger = logging.getLogger(__name__)

FABRICS_JSON = os.path.join(settings.DATA_DIR, "fabrics.json")


class FabricStore:
    """Single source of truth for fabric metadata."""

    def __init__(self) -> None:
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        init_db()
        self._migrate_json_if_needed()
        self._initialized = True
        logger.info("FabricStore ready")

    def _load_json_fabrics(self) -> List[Dict[str, Any]]:
        if not os.path.exists(FABRICS_JSON):
            return []
        try:
            with open(FABRICS_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [f for f in data if isinstance(f, dict) and f.get("id")]
            if isinstance(data, dict) and isinstance(data.get("fabrics"), list):
                return [f for f in data["fabrics"] if isinstance(f, dict) and f.get("id")]
        except Exception as exc:
            logger.warning("Could not read fabrics.json: %s", exc)
        return []

    def _migrate_json_if_needed(self) -> None:
        """Upsert any fabrics.json entries missing from the DB.

        Previously this bailed when DB count > 0, which left Release 2.0
        fabrics that only existed in JSON invisible to fabric_store.get —
        ontology discovery then fell through to vector-document LLM
        extraction (Record / Dataset / Medication).
        """
        fabrics = self._load_json_fabrics()
        if not fabrics:
            return
        session = get_session_factory()()
        try:
            existing = {r.id for r in session.query(FabricRecord.id).all()}
            deleted = {r.id for r in session.query(DeletedFabricRecord.id).all()}
            missing = [f for f in fabrics if f["id"] not in existing and f["id"] not in deleted]
            if not missing:
                return
            for fab in missing:
                self._upsert_record(session, fab, importing=True)
            session.commit()
            logger.info("Migrated %d missing fabrics from JSON to database", len(missing))
        except Exception as exc:
            session.rollback()
            logger.warning("JSON migration skipped: %s", exc)
        finally:
            session.close()

    def _record_to_dict(self, rec: FabricRecord) -> Dict[str, Any]:
        data = dict(rec.payload or {})
        data.update({
            "id": rec.id,
            "owner_id": rec.owner_id,
            "name": rec.name,
            "source_type": rec.source_type,
            "description": rec.description,
            "status": rec.status,
            "model_status": rec.model_status,
            "document_count": rec.document_count,
            "total_chunks": rec.total_chunks,
            "weave_domain": rec.weave_domain,
            "tags": rec.tags or [],
            "connection_info": rec.connection_info or {},
            "guardrails": rec.guardrails,
            "ontology_project_id": rec.ontology_project_id,
            "approved_ontology_version_id": rec.approved_ontology_version_id,
            "ontology_waiver": rec.ontology_waiver,
        })
        return sanitize_for_json(data)

    def _upsert_record(self, session, fabric: Dict[str, Any], *, importing: bool = False) -> FabricRecord:
        fid = fabric["id"]
        rec = session.get(FabricRecord, fid)
        if rec is None:
            if session.get(DeletedFabricRecord, fid) is not None:
                raise ValueError("Cannot save a deleted fabric")
            rec = FabricRecord(id=fid, payload={})
            session.add(rec)
        rec.name = fabric.get("name") or fid
        if not rec.owner_id:
            rec.owner_id = fabric.get("owner_id") or (fabric.get("access") or {}).get("owner_id")
            if not rec.owner_id and not importing:
                rec.owner_id = get_current_user_id()
        rec.source_type = fabric.get("source_type") or "unknown"
        rec.description = fabric.get("description")
        rec.status = fabric.get("status") or "active"
        rec.model_status = fabric.get("model_status") or "not_trained"
        rec.document_count = int(fabric.get("document_count") or 0)
        rec.total_chunks = int(fabric.get("total_chunks") or 0)
        rec.weave_domain = fabric.get("weave_domain")
        rec.tags = fabric.get("tags") or []
        rec.connection_info = fabric.get("connection_info") or {}
        rec.guardrails = fabric.get("guardrails")
        rec.ontology_project_id = fabric.get("ontology_project_id")
        rec.approved_ontology_version_id = fabric.get("approved_ontology_version_id")
        rec.ontology_waiver = bool(fabric.get("ontology_waiver", False))
        rec.payload = fabric
        rec.updated_at = datetime.utcnow()
        return rec

    def _catalog_rows(self) -> List[Dict[str, Any]]:
        # An empty database is a valid catalog, including after deleting the
        # last fabric. JSON is imported at startup, never on a read miss.
        with get_session_factory()() as session:
            query = session.query(FabricRecord).order_by(FabricRecord.created_at.desc())
            return [self._record_to_dict(r) for r in query.all()]

    def list_all_dicts(self) -> List[Dict[str, Any]]:
        rows = self._catalog_rows()
        user_id = get_current_user_id()
        if not user_id or auth_service.is_admin(auth_service.get_user_by_id(user_id)):
            return rows
        return [r for r in rows if can_view_fabric(r, user_id)]

    def get(self, fabric_id: str) -> Optional[Dict[str, Any]]:
        owner_id = get_current_user_id()
        with get_session_factory()() as session:
            rec = session.get(FabricRecord, fabric_id)
            if not rec:
                return None
            data = self._record_to_dict(rec)
            if not owner_id or auth_service.is_admin(session.get(UserRecord, owner_id)):
                return data
            return data if can_view_fabric(data, owner_id) else None

    def save(self, fabric: Dict[str, Any]) -> Dict[str, Any]:
        fabric = sanitize_for_json(fabric)
        with db_session() as session:
            self._upsert_record(session, fabric)
        self._write_json_backup()
        return fabric

    def save_all(self, fabrics: List[Dict[str, Any]]) -> None:
        with db_session() as session:
            for fab in fabrics:
                self._upsert_record(session, fab)
        self._write_json_backup()

    def delete(self, fabric_id: str) -> bool:
        """Delete as owner, active admin or an internal system caller."""
        user_id = get_current_user_id()
        with db_session() as session:
            rec = session.get(FabricRecord, fabric_id, with_for_update=True)
            if rec is None:
                return False
            if user_id and rec.owner_id != user_id:
                if not auth_service.is_admin(session.get(UserRecord, user_id)):
                    raise AccessDenied("Only the fabric owner or an administrator can delete this fabric.")

            # Commit the deletion marker with the row removal. A stale backup
            # or a job finishing after the delete must not recreate this ID.
            session.add(DeletedFabricRecord(id=fabric_id))
            for model in (GraphEdgeRecord, GraphNodeRecord, GraphBuildRunRecord):
                session.query(model).filter(model.fabric_id == fabric_id).delete(synchronize_session=False)
            session.delete(rec)

        try:
            self._write_json_backup()
        except Exception:
            # The transaction already committed. The marker protects against
            # a stale backup, and the caller must still clean up the artifacts.
            logger.warning("Fabric %s deleted but JSON backup failed", fabric_id, exc_info=True)
        return True

    def link_ontology(self, fabric_id: str, project_id: str, version_id: Optional[str] = None) -> bool:
        fabric = self.get(fabric_id)
        if not fabric:
            return False
        fabric["ontology_project_id"] = project_id
        if version_id:
            fabric["approved_ontology_version_id"] = version_id
        self.save(fabric)
        return True

    def _write_json_backup(self) -> None:
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        # The backup is shared, not scoped to the user making the change.
        fabrics = self._catalog_rows()
        tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=settings.DATA_DIR, delete=False)
        try:
            with tmp as f:
                json.dump(fabrics, f, indent=2, default=str)
            os.replace(tmp.name, FABRICS_JSON)
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)


fabric_store = FabricStore()

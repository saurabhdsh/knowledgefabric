"""Exercise the real delete endpoint, authentication and catalog on a temporary database."""
import json
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import fabric_delete
from app.core.config import settings
from app.core.jwt_auth import JWTAuthMiddleware
from app.db import session as database
from app.db.models import FabricJobRecord, GraphEdgeRecord, GraphNodeRecord, UserRecord
from app.services.auth_service import auth_service
from app.services.platform import fabric_store as catalog


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_AUTH_DISABLED", "0")
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_SessionLocal", None)
    backup = tmp_path / "fabrics.json"
    monkeypatch.setattr(catalog, "FABRICS_JSON", str(backup))
    store = catalog.FabricStore()
    store.initialize()
    monkeypatch.setattr(fabric_delete, "fabric_store", store)
    cleanup = Mock()
    monkeypatch.setattr(fabric_delete, "_cleanup_artifacts", cleanup)
    with database.db_session() as session:
        for uid in ("admin", "owner", "viewer"):
            session.add(UserRecord(
                id=uid, username=uid, display_name=uid, password_hash="unused",
                role="admin" if uid == "admin" else "user",
            ))
    app = FastAPI()
    app.add_middleware(JWTAuthMiddleware)
    app.include_router(fabric_delete.router, prefix="/api/v1/knowledge")
    with TestClient(app) as client:
        def delete(uid, fid="fabric-1"):
            token = auth_service.create_access_token(auth_service.get_user_by_id(uid))
            return client.delete(f"/api/v1/knowledge/{fid}", headers={"Authorization": f"Bearer {token}"})

        yield store, delete, cleanup, backup
    database.get_engine().dispose()


@pytest.mark.parametrize("actor,owner", [("owner", "owner"), ("admin", "owner"), ("admin", None)])
def test_permitted_delete_survives_refresh_and_restart(env, actor, owner):
    store, delete, cleanup, backup = env
    store.save({"id": "fabric-1", "owner_id": owner})
    stale = backup.read_text()
    other_worker = catalog.FabricStore()
    other_worker.initialize()
    with database.db_session() as session:
        session.add(FabricJobRecord(fabric_id="fabric-1", job_type="graph_build"))
        for key in ("a", "b"):
            session.add(GraphNodeRecord(
                id=key, fabric_id="fabric-1", ontology_version_id="v1", label=key, normalized_name=key,
            ))
        session.add(GraphEdgeRecord(
            fabric_id="fabric-1", source_node_id="a", target_node_id="b",
            relationship_type="mentions", ontology_version_id="v1",
        ))

    response = delete(actor)
    assert response.status_code == 200 and response.json()["success"] is True
    cleanup.assert_called_once_with("fabric-1")
    assert store.list_all_dicts() == []
    assert other_worker.get("fabric-1") is None
    assert json.loads(backup.read_text()) == []
    with database.db_session() as session:
        for model in (FabricJobRecord, GraphNodeRecord, GraphEdgeRecord):
            assert session.query(model).count() == 0

    # Simulate an old backup reappearing and a job completing after deletion.
    backup.write_text(stale)
    restarted = catalog.FabricStore()
    restarted.initialize()
    with pytest.raises(ValueError, match="deleted fabric"):
        other_worker.save(json.loads(stale)[0])
    assert restarted.get("fabric-1") is None
    assert restarted.list_all_dicts() == []
    assert delete(actor).status_code == 404
    cleanup.assert_called_once()


def test_shared_visibility_does_not_grant_delete_or_cleanup(env):
    store, delete, cleanup, backup = env
    store.save({
        "id": "fabric-1", "owner_id": "owner",
        "access": {"owner_id": "owner", "grants": [{"user_id": "viewer", "role": "viewer"}]},
    })
    original = backup.read_bytes()
    assert delete("viewer").status_code == 403
    assert delete("viewer", "missing").status_code == 404
    assert store.get("fabric-1")["owner_id"] == "owner"
    assert backup.read_bytes() == original
    cleanup.assert_not_called()


def test_deleting_own_fabric_preserves_other_owners_in_backup(env):
    store, delete, cleanup, backup = env
    store.save_all([{"id": "fabric-1", "owner_id": "owner"}, {"id": "other", "owner_id": "viewer"}])
    assert delete("owner").status_code == 200
    assert [row["id"] for row in json.loads(backup.read_text())] == ["other"]
    assert store.get("other")["owner_id"] == "viewer"
    cleanup.assert_called_once_with("fabric-1")


def test_failed_catalog_commit_never_cleans_artifacts(env, monkeypatch):
    store, delete, cleanup, backup = env
    store.save({"id": "fabric-1", "owner_id": "owner"})
    original = backup.read_bytes()
    monkeypatch.setattr(database.Session, "commit", Mock(side_effect=RuntimeError("commit failed")))
    assert delete("owner").status_code == 500
    assert store.get("fabric-1") is not None
    assert backup.read_bytes() == original
    cleanup.assert_not_called()


def test_http_without_user_cannot_delete_as_system(env, monkeypatch):
    store, delete, cleanup, _ = env
    store.save({"id": "fabric-1", "owner_id": "owner"})
    monkeypatch.setenv("JWT_AUTH_DISABLED", "1")
    assert delete("owner").status_code == 401
    assert store.get("fabric-1") is not None
    cleanup.assert_not_called()


def test_failed_backup_cannot_restore_deleted_id_or_block_legacy_import(env, monkeypatch):
    store, delete, cleanup, backup = env
    store.save({"id": "fabric-1", "owner_id": "owner"})
    monkeypatch.setattr(store, "_write_json_backup", Mock(side_effect=OSError("disk full")))
    assert delete("owner").status_code == 200
    cleanup.assert_called_once_with("fabric-1")
    stale = json.loads(backup.read_text())
    assert stale[0]["id"] == "fabric-1"
    backup.write_text(json.dumps(stale + [{"id": "legacy", "owner_id": "owner"}]))
    restarted = catalog.FabricStore()
    restarted.initialize()
    assert [r["id"] for r in restarted.list_all_dicts()] == ["legacy"]

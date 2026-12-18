"""Owner/admin-only catalog deletion and post-commit artifact cleanup."""
import logging

from fastapi import APIRouter, HTTPException

from app.core.user_context import get_current_user_id
from app.services.enterprise.ops import AccessDenied
from app.services.platform.fabric_store import fabric_store

router = APIRouter()
logger = logging.getLogger(__name__)


def _cleanup_artifacts(fabric_id: str) -> None:
    from app.services.fabric_pipeline.pipelines import delete_fabric_artifacts
    from app.services.vector_service import vector_service

    try:
        vector_service.delete_source_documents(fabric_id)
    except Exception:
        logger.warning("Vector cleanup failed for %s", fabric_id, exc_info=True)
    delete_fabric_artifacts(fabric_id)


@router.delete("/{fabric_id}")
def delete_knowledge_fabric(fabric_id: str):
    # A missing identity is reserved for internal store operations, never HTTP.
    if not get_current_user_id():
        raise HTTPException(status_code=401, detail="Sign in to delete a fabric.")
    try:
        removed = fabric_store.delete(fabric_id)
    except AccessDenied as exc:
        raise HTTPException(status_code=403, detail=exc.reason) from exc
    except Exception as exc:
        logger.exception("Catalog deletion failed for %s", fabric_id)
        raise HTTPException(status_code=500, detail="Failed to delete knowledge fabric.") from exc
    if not removed:
        raise HTTPException(status_code=404, detail="Knowledge fabric not found.")

    # At this point the deletion is committed. Never run cleanup on a denied
    # or missing fabric, or tell the client to retry an already committed delete.
    try:
        _cleanup_artifacts(fabric_id)
    except Exception:
        logger.exception("Artifact cleanup failed for deleted fabric %s", fabric_id)
    return {"success": True, "message": "Knowledge fabric deleted"}

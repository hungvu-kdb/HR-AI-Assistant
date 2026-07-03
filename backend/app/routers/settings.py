"""
LLM connection endpoints.

A connection is a reusable, named LLM configuration. Users can create/edit/delete
connections and mark one as active; the active connection drives the whole
CV parsing + scoring flow.

The API key is write-only: it can be set/updated but is never returned to the
client (only a boolean `api_key_set` is exposed).
"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas, models
from ..database import get_db
from ..services import settings_service, llm_client

router = APIRouter(prefix="/api/connections", tags=["connections"])


def _to_out(conn: models.LLMConnection) -> schemas.ConnectionOut:
    return schemas.ConnectionOut(
        id=conn.id,
        name=conn.name,
        provider=conn.provider or "none",
        model=conn.model or "",
        base_url=conn.base_url or "",
        extraction_prompt=conn.extraction_prompt or "",
        scoring_prompt=conn.scoring_prompt or "",
        confidence_threshold=conn.confidence_threshold if conn.confidence_threshold is not None else 0.6,
        api_key_set=bool(conn.api_key),
        is_active=bool(conn.is_active),
        llm_enabled=settings_service.llm_is_enabled(conn),
        created_at=conn.created_at,
        updated_at=conn.updated_at,
    )


@router.get("", response_model=List[schemas.ConnectionOut])
def list_connections(db: Session = Depends(get_db)):
    # Ensure at least one connection exists (seeds a default).
    settings_service.get_active_connection(db)
    return [_to_out(c) for c in settings_service.list_connections(db)]


@router.get("/ollama/models", response_model=schemas.OllamaModelsResult)
def list_ollama_models(base_url: str = ""):
    """List models installed on the local Ollama server (for the UI dropdown)."""
    result = llm_client.list_ollama_models(base_url)
    return schemas.OllamaModelsResult(**result)


@router.post("", response_model=schemas.ConnectionOut, status_code=201)
def create_connection(payload: schemas.ConnectionCreate, db: Session = Depends(get_db)):
    conn = settings_service.create_connection(db, payload.model_dump(exclude_unset=True))
    return _to_out(conn)


@router.put("/{connection_id}", response_model=schemas.ConnectionOut)
def update_connection(connection_id: str, payload: schemas.ConnectionUpdate, db: Session = Depends(get_db)):
    conn = settings_service.update_connection(db, connection_id, payload.model_dump(exclude_unset=True))
    if conn is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    return _to_out(conn)


@router.post("/{connection_id}/activate", response_model=schemas.ConnectionOut)
def activate_connection(connection_id: str, db: Session = Depends(get_db)):
    conn = settings_service.set_active(db, connection_id)
    if conn is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    return _to_out(conn)


@router.post("/{connection_id}/test", response_model=schemas.SettingsTestResult)
def test_connection(connection_id: str, db: Session = Depends(get_db)):
    conn = settings_service.get_connection(db, connection_id)
    if conn is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    if not settings_service.llm_is_enabled(conn):
        return schemas.SettingsTestResult(
            ok=False,
            message="This connection has no LLM enabled. Set a provider (anthropic/openai) and API key first.",
        )
    result = llm_client.test_connection(conn)
    return schemas.SettingsTestResult(ok=result["ok"], message=result["message"])


@router.delete("/{connection_id}", status_code=204)
def delete_connection(connection_id: str, db: Session = Depends(get_db)):
    ok = settings_service.delete_connection(db, connection_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Connection not found")
    return None

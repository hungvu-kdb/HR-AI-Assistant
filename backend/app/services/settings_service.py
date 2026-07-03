"""
LLM connection management — connections are stored in the DB so they can be
created/edited/activated from the UI without restarting the server.

A "connection" is a reusable named LLM configuration. Exactly one connection is
active at a time; the active one is used for the whole CV parsing + scoring flow.

On first run a default connection is seeded from environment variables (.env) if
an ANTHROPIC_API_KEY is present, otherwise a "none" (offline heuristic) connection.
"""
from typing import List, Optional

from sqlalchemy.orm import Session

from .. import models
from ..config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, DEFAULT_CONFIDENCE_THRESHOLD
from .. import llm_defaults as d

UPDATABLE_FIELDS = [
    "name",
    "provider",
    "api_key",
    "model",
    "base_url",
    "extraction_prompt",
    "scoring_prompt",
    "confidence_threshold",
]


def list_connections(db: Session) -> List[models.LLMConnection]:
    return (
        db.query(models.LLMConnection)
        .order_by(models.LLMConnection.created_at.asc())
        .all()
    )


def _ensure_seeded(db: Session) -> None:
    if db.query(models.LLMConnection).count() > 0:
        return
    has_key = bool(ANTHROPIC_API_KEY)
    conn = models.LLMConnection(
        name="Default (Anthropic)" if has_key else "Default (Offline)",
        provider=d.DEFAULT_PROVIDER if has_key else "none",
        api_key=ANTHROPIC_API_KEY or "",
        model=ANTHROPIC_MODEL or d.DEFAULT_ANTHROPIC_MODEL,
        base_url="",
        extraction_prompt=d.DEFAULT_EXTRACTION_PROMPT,
        scoring_prompt=d.DEFAULT_SCORING_PROMPT,
        confidence_threshold=DEFAULT_CONFIDENCE_THRESHOLD,
        is_active=1,
    )
    db.add(conn)
    db.commit()


def get_active_connection(db: Session) -> Optional[models.LLMConnection]:
    _ensure_seeded(db)
    conn = (
        db.query(models.LLMConnection)
        .filter(models.LLMConnection.is_active == 1)
        .first()
    )
    if conn is None:
        # No active one — promote the first available, if any.
        conn = db.query(models.LLMConnection).order_by(models.LLMConnection.created_at.asc()).first()
        if conn is not None:
            conn.is_active = 1
            db.commit()
            db.refresh(conn)
    return conn


def get_connection(db: Session, connection_id: str) -> Optional[models.LLMConnection]:
    return (
        db.query(models.LLMConnection)
        .filter(models.LLMConnection.id == connection_id)
        .first()
    )


def create_connection(db: Session, data: dict) -> models.LLMConnection:
    _ensure_seeded(db)
    conn = models.LLMConnection(
        name=data.get("name") or "New Connection",
        provider=data.get("provider") or "none",
        api_key=data.get("api_key") or "",
        model=data.get("model") or "",
        base_url=data.get("base_url") or "",
        extraction_prompt=data.get("extraction_prompt") or d.DEFAULT_EXTRACTION_PROMPT,
        scoring_prompt=data.get("scoring_prompt") or d.DEFAULT_SCORING_PROMPT,
        confidence_threshold=data.get("confidence_threshold")
        if data.get("confidence_threshold") is not None
        else DEFAULT_CONFIDENCE_THRESHOLD,
        is_active=0,
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)

    # First connection becomes active automatically.
    if db.query(models.LLMConnection).count() == 1:
        _set_active(db, conn.id)
        db.refresh(conn)
    return conn


def update_connection(db: Session, connection_id: str, data: dict) -> Optional[models.LLMConnection]:
    conn = get_connection(db, connection_id)
    if conn is None:
        return None
    for field in UPDATABLE_FIELDS:
        if field in data and data[field] is not None:
            setattr(conn, field, data[field])
    db.commit()
    db.refresh(conn)
    return conn


def _set_active(db: Session, connection_id: str) -> None:
    for conn in db.query(models.LLMConnection).all():
        conn.is_active = 1 if conn.id == connection_id else 0
    db.commit()


def set_active(db: Session, connection_id: str) -> Optional[models.LLMConnection]:
    conn = get_connection(db, connection_id)
    if conn is None:
        return None
    _set_active(db, connection_id)
    db.refresh(conn)
    return conn


def delete_connection(db: Session, connection_id: str) -> bool:
    conn = get_connection(db, connection_id)
    if conn is None:
        return False
    was_active = conn.is_active == 1
    db.delete(conn)
    db.commit()
    if was_active:
        # Promote another connection to active, if any remain.
        nxt = db.query(models.LLMConnection).order_by(models.LLMConnection.created_at.asc()).first()
        if nxt is not None:
            _set_active(db, nxt.id)
    return True


def llm_is_enabled(conn: Optional[models.LLMConnection]) -> bool:
    if conn is None:
        return False
    # Ollama runs locally and needs no API key — just the provider selected.
    if conn.provider == "ollama":
        return True
    return conn.provider in ("anthropic", "openai") and bool(conn.api_key)

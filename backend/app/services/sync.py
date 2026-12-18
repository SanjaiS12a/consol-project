"""Idempotent client_event_id deduplication service for offline mobile sync."""

from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SyncEvent


def get_existing_sync_event(db: Session, client_event_id: str | None) -> SyncEvent | None:
    """Return prior SyncEvent if this client_event_id was already processed."""
    if not client_event_id:
        return None
    return db.scalar(select(SyncEvent).where(SyncEvent.client_event_id == client_event_id))


def save_sync_event(
    db: Session,
    *,
    client_event_id: str | None,
    event_type: str,
    entity_type: str,
    entity_id: int | None,
    actor_user_id: int,
    response_payload: Any,
) -> None:
    """Persist processed event result so offline retries replay idempotently."""
    if not client_event_id:
        return
    event = SyncEvent(
        client_event_id=client_event_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        response_payload=jsonable_encoder(response_payload),
    )
    db.add(event)

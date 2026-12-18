"""Audit logging helper for tracking all write mutations."""

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    client_event_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active transaction."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        client_event_id=client_event_id,
        details=details or {},
    )
    db.add(entry)
    return entry

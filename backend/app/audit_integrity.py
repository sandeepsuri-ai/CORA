from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


AUDIT_CHAIN_VERSION = "sha256-v1"
AUDIT_GENESIS_DIGEST = "0" * 64


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def audit_scope_key(tenant_id: str, project_id: str | None) -> str:
    scope = canonical_json({"project_id": project_id, "tenant_id": tenant_id})
    return hashlib.sha256(scope.encode("utf-8")).hexdigest()


def canonical_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def audit_event_digest(
    *,
    event_id: str,
    tenant_id: str,
    project_id: str | None,
    sequence: int,
    previous_digest: str,
    actor: str,
    event_type: str,
    status: str,
    details: dict[str, Any],
    created_at: datetime,
) -> str:
    payload = {
        "actor": actor,
        "chain_version": AUDIT_CHAIN_VERSION,
        "created_at": canonical_timestamp(created_at),
        "details": details,
        "event_id": event_id,
        "event_type": event_type,
        "previous_digest": previous_digest,
        "project_id": project_id,
        "sequence": sequence,
        "status": status,
        "tenant_id": tenant_id,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
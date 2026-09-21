from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from app.database import RunStore, sqlite_url
from app.retention_lifecycle import RetentionLifecycle
from app.settings import get_settings
from app.storage.objects import LocalFileObjectBackend


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview or apply scoped CORA retention cleanup.")
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--database-url", default=os.getenv("CORA_DATABASE_URL"))
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--now", type=datetime.fromisoformat)
    args = parser.parse_args()

    settings = get_settings()
    store = RunStore(args.database_url or sqlite_url(Path("cora.db").resolve()))
    object_backend = (
        LocalFileObjectBackend(Path(settings.encrypted_object_path))
        if settings.reference_storage_backend == "encrypted_local"
        else None
    )
    lifecycle = RetentionLifecycle(
        store,
        object_backend,
        clock=(lambda: args.now) if args.now else None,
    )
    print(
        json.dumps(
            lifecycle.run(args.tenant_id, args.project_id, apply=args.apply),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
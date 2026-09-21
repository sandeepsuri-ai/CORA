from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from scripts.backup_postgres import connection_options, validate_archive


def restore_backup(backup: Path, database_url: str) -> None:
    if not backup.is_file():
        raise ValueError("Backup file does not exist.")
    connection, environment = connection_options(database_url)
    try:
        validate_archive(backup)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError("Backup is not a valid PostgreSQL custom-format archive.") from error
    subprocess.run(
        [
            "pg_restore",
            "--clean",
            "--if-exists",
            "--no-owner",
            *connection,
            str(backup),
        ],
        check=True,
        env=environment,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore a CORA PostgreSQL custom-format backup.")
    parser.add_argument("backup", type=Path)
    parser.add_argument("--database-url", default=os.getenv("CORA_DATABASE_URL"))
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if not args.confirm:
        raise SystemExit("Restore is destructive; pass --confirm.")
    try:
        restore_backup(args.backup, args.database_url or "")
    except ValueError as error:
        raise SystemExit(str(error)) from error
    except FileNotFoundError as error:
        raise SystemExit("PostgreSQL client tools are required; use the CORA backend image.") from error


if __name__ == "__main__":
    main()

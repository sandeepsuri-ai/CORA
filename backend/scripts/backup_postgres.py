from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


_LIBPQ_ENV = {
    "connect_timeout": "PGCONNECT_TIMEOUT",
    "sslcert": "PGSSLCERT",
    "sslkey": "PGSSLKEY",
    "sslmode": "PGSSLMODE",
    "sslrootcert": "PGSSLROOTCERT",
}


def connection_options(database_url: str) -> tuple[list[str], dict[str, str]]:
    normalized_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    parsed = urlsplit(normalized_url)
    if parsed.scheme != "postgresql" or not parsed.path.lstrip("/"):
        raise ValueError("A PostgreSQL CORA_DATABASE_URL is required.")

    options = ["--dbname", unquote(parsed.path.lstrip("/"))]
    if parsed.hostname:
        options.extend(["--host", parsed.hostname])
    if parsed.port:
        options.extend(["--port", str(parsed.port)])
    if parsed.username:
        options.extend(["--username", unquote(parsed.username)])

    environment = os.environ.copy()
    if parsed.password:
        environment["PGPASSWORD"] = unquote(parsed.password)
    query = parse_qs(parsed.query, keep_blank_values=True)
    for parameter, environment_name in _LIBPQ_ENV.items():
        if parameter in query:
            environment[environment_name] = query[parameter][-1]
    return options, environment


def validate_archive(backup: Path) -> None:
    subprocess.run(
        ["pg_restore", "--list", str(backup)],
        check=True,
        capture_output=True,
        text=True,
    )


def create_backup(output: Path, database_url: str) -> None:
    connection, environment = connection_options(database_url)
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["pg_dump", "--format=custom", "--no-owner", "--file", str(output), *connection],
        check=True,
        env=environment,
    )
    try:
        validate_archive(output)
    except (OSError, subprocess.CalledProcessError) as error:
        output.unlink(missing_ok=True)
        raise SystemExit("PostgreSQL backup archive failed integrity validation.") from error


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a PostgreSQL custom-format CORA backup.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--database-url", default=os.getenv("CORA_DATABASE_URL"))
    args = parser.parse_args()
    try:
        create_backup(args.output, args.database_url or "")
    except ValueError as error:
        raise SystemExit(str(error)) from error
    except FileNotFoundError as error:
        raise SystemExit("PostgreSQL client tools are required; use the CORA backend image.") from error
    print(args.output.resolve())


if __name__ == "__main__":
    main()

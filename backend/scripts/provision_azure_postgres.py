from __future__ import annotations

import os

import psycopg
from psycopg import sql


def required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Required environment variable {name} is not set.")
    return value


def main() -> None:
    host = required("PGHOST")
    port = required("PGPORT")
    admin_user = required("PGADMINUSER")
    admin_password = required("PGADMINPASSWORD")
    app_user = required("PGAPPUSER")
    app_password = required("PGAPPPASSWORD")
    app_database = required("PGAPPDATABASE")
    sslrootcert = required("PGSSLROOTCERT")
    connection_options = {
        "host": host,
        "port": port,
        "user": admin_user,
        "password": admin_password,
        "sslmode": "verify-full",
        "sslrootcert": sslrootcert,
        "autocommit": True,
    }

    with psycopg.connect(dbname="postgres", **connection_options) as connection:
        role_exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (app_user,)
        ).fetchone()
        if role_exists is None:
            connection.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(app_user), sql.Literal(app_password)
                )
            )
        else:
            connection.execute(
                sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    sql.Identifier(app_user), sql.Literal(app_password)
                )
            )
        connection.execute(
            sql.SQL(
                "ALTER ROLE {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOINHERIT NOREPLICATION"
            ).format(sql.Identifier(app_user))
        )

        database_exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (app_database,)
        ).fetchone()
        if database_exists is None:
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(app_database), sql.Identifier(app_user)
                )
            )

    with psycopg.connect(dbname=app_database, **connection_options) as connection:
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        connection.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                sql.Identifier(app_user)
            )
        )

    print(f"Application role '{app_user}' and database '{app_database}' are ready.")


if __name__ == "__main__":
    main()
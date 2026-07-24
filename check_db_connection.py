#!/usr/bin/env python3
"""Verify SQL Server connectivity using settings from .env."""

import sys

from db import close_db_connection, get_db_connection


def check_db_connection() -> dict:
    """Connect, run a simple query, and return server/database info."""
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                DB_NAME() AS database_name,
                @@SERVERNAME AS server_name,
                @@VERSION AS version
            """
        )
        row = cursor.fetchone()
        return {
            "database_name": row.database_name,
            "server_name": row.server_name,
            "version": row.version.split("\n")[0],
        }
    finally:
        close_db_connection(connection)


def main() -> None:
    try:
        info = check_db_connection()
    except ValueError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        print(
            "Set DB_MS_HOSTNAME, DB_MS_USERNAME, DB_MS_PASSWORD, and DB_MS_NAME in .env",
            file=sys.stderr,
        )
        raise SystemExit(1) from error
    except Exception as error:
        print(f"Connection failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error

    print("Database connection OK")
    print(f"  Server:   {info['server_name']}")
    print(f"  Database: {info['database_name']}")
    print(f"  Version:  {info['version']}")


if __name__ == "__main__":
    main()

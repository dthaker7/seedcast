"""Fail-closed PostgreSQL configuration for public Seedcast deployments.

Production requires Postgres, TLS and a bounded connection timeout.
Do not log the DATABASE_URL or embed credentials in exceptions.
"""
from urllib.parse import urlsplit

import dj_database_url


def secure_database_configuration(database_url, *, debug, base_dir):
    if not database_url:
        if not debug:
            raise RuntimeError("Production requires a PostgreSQL DATABASE_URL.")
        database_url = f"sqlite:///{base_dir / 'db.sqlite3'}"

    scheme = urlsplit(database_url).scheme.lower()
    if not debug and scheme not in ("postgres", "postgresql"):
        raise RuntimeError("Production requires PostgreSQL, not SQLite or other backends.")

    try:
        database = dj_database_url.parse(
            database_url, conn_max_age=0, conn_health_checks=True
        )
    except (ValueError, KeyError) as exc:
        raise RuntimeError("Invalid database connection configuration.") from exc

    if database["ENGINE"] == "django.db.backends.postgresql":
        options = database.setdefault("OPTIONS", {})
        # Prevent an explicitly insecure sslmode in the connection URL from winning.
        # sslmode=require validates encryption; verify-full with a trusted CA is
        # a stronger future upgrade for server-identity verification.
        if not debug:
            requested = str(options.get("sslmode", "")).lower()
            if requested not in ("verify-ca", "verify-full"):
                options["sslmode"] = "require"
            options["connect_timeout"] = 10
            # Keep application connections short-lived on the free-tier pool.
    return database

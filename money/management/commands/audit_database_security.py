"""Read-only production DB security checks; no credentials or financial rows output."""
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Check database connection TLS and Postgres role privileges without reading user data."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stderr.write(self.style.WARNING("Database audit requires PostgreSQL."))
            return
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT s.ssl, s.version, s.cipher,
                       r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolbypassrls
                FROM pg_stat_ssl s
                CROSS JOIN pg_roles r
                WHERE s.pid = pg_backend_pid() AND r.rolname = current_user
            """)
            row = cursor.fetchone()
        if not row:
            self.stderr.write(self.style.WARNING("Unable to verify connection TLS or role privileges."))
            return
        ssl, version, cipher, superuser, createdb, createrole, bypassrls = row
        self.stdout.write("TLS active: " + str(bool(ssl)))
        self.stdout.write("TLS protocol: " + str(version or "none"))
        self.stdout.write("Role can create databases: " + str(bool(createdb)))
        self.stdout.write("Role can create roles: " + str(bool(createrole)))
        self.stdout.write("Role bypasses row-level security: " + str(bool(bypassrls)))
        if not ssl:
            raise RuntimeError("Database connection is NOT TLS-encrypted.")
        if any((superuser, createdb, createrole, bypassrls)):
            self.stderr.write(self.style.WARNING(
                "Application role has elevated permissions; migrate to a least-privilege role."
            ))
        else:
            self.stdout.write(self.style.SUCCESS("No elevated PostgreSQL role flags detected."))

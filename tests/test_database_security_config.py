"""Deployment database configuration regression checks (no live DB secrets)."""
from pathlib import Path
from django.test import SimpleTestCase
from config.database_security import secure_database_configuration


class DatabaseSecurityConfigurationTests(SimpleTestCase):
    def test_production_rejects_missing_database(self):
        with self.assertRaises(RuntimeError):
            secure_database_configuration(None, debug=False, base_dir=Path("/tmp"))

    def test_production_rejects_sqlite(self):
        with self.assertRaises(RuntimeError):
            secure_database_configuration("sqlite:////tmp/demo.db", debug=False, base_dir=Path("/tmp"))

    def test_production_rejects_tls_disabled_in_url(self):
        config = secure_database_configuration(
            "postgresql://dbuser:secret@db.example.com:5432/demo?sslmode=disable",
            debug=False, base_dir=Path("/tmp")
        )
        self.assertEqual(config["OPTIONS"]["sslmode"], "require")
        self.assertEqual(config["OPTIONS"]["connect_timeout"], 10)

    def test_production_preserves_stronger_tls_mode(self):
        config = secure_database_configuration(
            "postgres://dbuser:secret@db.example.com/demo?sslmode=verify-full",
            debug=False, base_dir=Path("/tmp")
        )
        self.assertEqual(config["OPTIONS"]["sslmode"], "verify-full")

    def test_local_sqlite_remains_available(self):
        config = secure_database_configuration(None, debug=True, base_dir=Path("/tmp"))
        self.assertEqual(config["ENGINE"], "django.db.backends.sqlite3")

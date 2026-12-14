"""Tests for Supabase Postgres translation helpers, HybridRow, DSN isolation, and schema RLS/indexes."""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402


def test_translate_sql_for_postgres_handles_placeholders_quotes_and_like():
    sql = "SELECT * FROM hosts_stations WHERE name LIKE ? AND note = '?' AND price >= ?"
    pg = db.translate_sql_for_postgres(sql)
    assert pg == "SELECT * FROM hosts_stations WHERE name ILIKE %s AND note = '?' AND price >= %s"

    ins = "INSERT OR IGNORE INTO settings (key, value_json, updated_at, updated_by) VALUES (?, ?, ?, 'system')"
    pg_ins = db.translate_sql_for_postgres(ins)
    assert pg_ins.startswith("INSERT INTO settings")
    assert "ON CONFLICT DO NOTHING" in pg_ins
    assert pg_ins.count("%s") == 3


def test_hybrid_row_supports_index_and_dict_access():
    row = db.HybridRow(["cnt", "label"], [42, "VoltRoute"])
    assert row[0] == 42
    assert row[1] == "VoltRoute"
    assert row["cnt"] == 42
    assert row["label"] == "VoltRoute"
    assert dict(row) == {"cnt": 42, "label": "VoltRoute"}


def test_postgres_dsn_respects_test_isolation_and_enforces_ssl(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres")
    monkeypatch.delenv("VOLTROUTE_DB_PATH", raising=False)
    monkeypatch.delenv("VOLTROUTE_USE_POSTGRES", raising=False)
    dsn = db.get_postgres_dsn()
    assert dsn is not None
    assert "sslmode=require" in dsn

    # Test fixture setting VOLTROUTE_DB_PATH keeps tests on local SQLite unless VOLTROUTE_USE_POSTGRES=true
    monkeypatch.setenv("VOLTROUTE_DB_PATH", "/tmp/isolated_test.db")
    assert db.get_postgres_dsn() is None

    monkeypatch.setenv("VOLTROUTE_USE_POSTGRES", "true")
    assert db.get_postgres_dsn() is not None


def test_supabase_schema_sql_covers_all_tables_indexes_and_rls():
    sql = db.SUPABASE_SCHEMA_PATH.read_text(encoding="utf-8")
    expected_tables = [
        "public_stations",
        "users",
        "hosts_stations",
        "vehicles",
        "bookings",
        "sessions",
        "ratings",
        "reports",
        "admins",
        "audit_logs",
        "settings",
        "recommendation_events",
    ]
    for tbl in expected_tables:
        assert f"CREATE TABLE IF NOT EXISTS public.{tbl}" in sql
        assert f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;" in sql

    assert "CREATE INDEX IF NOT EXISTS idx_vehicles_user_id" in sql
    assert "CREATE INDEX IF NOT EXISTS idx_bookings_user_id" in sql
    assert "CREATE INDEX IF NOT EXISTS idx_bookings_station_status" in sql
    assert "CREATE INDEX IF NOT EXISTS idx_hosts_owner_user_id" in sql
    assert "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;" in sql

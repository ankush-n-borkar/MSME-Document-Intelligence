"""
Configuration and PostgreSQL connection-string tests.
Verifies special-character password handling, Settings.postgres_conn_str presence,
root .env resolution across working directories, and consistent usage in connection.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from psycopg.conninfo import conninfo_to_dict

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import ROOT_DIR, Settings, settings
from app.repositories.postgresql import connection as pg_conn


def test_settings_has_postgres_conn_str_and_handles_special_chars():
    special_pw = "p@ss#word/with:special'chars%123"
    cfg = Settings(
        POSTGRES_HOST="localhost",
        POSTGRES_PORT=5432,
        POSTGRES_DB="msme_document_intelligence",
        POSTGRES_USER="msme_app",
        POSTGRES_PASSWORD=special_pw,
    )

    conninfo = cfg.postgres_conn_str
    parsed = conninfo_to_dict(conninfo)

    assert parsed["host"] == "localhost"
    assert parsed["port"] == "5432"
    assert parsed["dbname"] == "msme_document_intelligence"
    assert parsed["user"] == "msme_app"
    assert parsed["password"] == special_pw


def test_env_loading_uses_project_root_regardless_of_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("POSTGRES_USER", "msme_app")
    monkeypatch.setenv("POSTGRES_PASSWORD", "@test#pw/1:2")
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_DB", "msme_document_intelligence")

    cfg = Settings()
    parsed = conninfo_to_dict(cfg.postgres_conn_str)
    assert parsed["user"] == "msme_app"
    assert parsed["password"] == "@test#pw/1:2"
    assert parsed["host"] == "localhost"
    assert parsed["dbname"] == "msme_document_intelligence"
    assert (ROOT_DIR / "backend").is_dir()


def test_postgres_connection_paths_use_settings_conninfo():
    assert hasattr(settings, "postgres_conn_str")
    expected_conninfo = settings.postgres_conn_str

    fake_conn = MagicMock()
    fake_cur = MagicMock()
    fake_cur.fetchone.return_value = {"ok": 1}
    fake_conn.__enter__.return_value = fake_conn
    fake_conn.cursor.return_value.__enter__.return_value = fake_cur

    with patch("app.repositories.postgresql.connection.psycopg.connect", return_value=fake_conn) as mock_connect:
        assert pg_conn.check_postgres_health() is True
        mock_connect.assert_called_once()
        assert mock_connect.call_args.args[0] == expected_conninfo

        mock_connect.reset_mock()
        with pg_conn.get_db_cursor() as cur:
            assert cur is fake_cur
        mock_connect.assert_called_once()
        assert mock_connect.call_args.args[0] == expected_conninfo

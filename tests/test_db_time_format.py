"""DB 타임스탬프가 ISO-8601 'T' 구분자로 저장되는지 검증.

과거 bug: 공백 구분자와 'T' 구분자가 섞여 cutoff 문자열 비교가 틀어짐.
"""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture
def temp_db(monkeypatch):
    """임시 DB로 utils.db 모듈을 재초기화한다."""
    tmp_dir = Path(tempfile.mkdtemp())
    db_path = tmp_dir / "test_nias.db"

    import utils.db as db_mod
    monkeypatch.setattr(db_mod, "DB_PATH", db_path)
    # 재초기화
    db_mod.init_db()
    return db_mod


def test_now_iso_returns_iso_t_format(temp_db):
    ts = temp_db.now_iso()
    # 2026-04-23T12:34:56 형태
    assert "T" in ts
    assert " " not in ts
    assert len(ts) == 19


def test_schema_default_uses_t_separator(temp_db):
    """SQLite DEFAULT가 'T' 구분자 포맷을 써야 한다."""
    conn = temp_db.get_connection()
    try:
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'news_items'"
        ).fetchone()
        sql = row[0]
        assert "strftime" in sql
        assert "%Y-%m-%dT%H:%M:%S" in sql
    finally:
        conn.close()


def test_migration_converts_space_to_t(temp_db, monkeypatch):
    """구 형식('YYYY-MM-DD HH:MM:SS') 행이 있으면 init_db 마이그레이션이 'T'로 바꾼다."""
    conn = temp_db.get_connection()
    try:
        conn.execute(
            "INSERT INTO news_items (id, title, source, url, collected_time) "
            "VALUES ('x', 't', 's', 'http://x', '2026-04-23 12:00:00')"
        )
        conn.commit()
    finally:
        conn.close()

    # 재실행 → 마이그레이션 발동
    temp_db.init_db()

    conn = temp_db.get_connection()
    try:
        ts = conn.execute(
            "SELECT collected_time FROM news_items WHERE id = 'x'"
        ).fetchone()[0]
        assert ts == "2026-04-23T12:00:00"
    finally:
        conn.close()

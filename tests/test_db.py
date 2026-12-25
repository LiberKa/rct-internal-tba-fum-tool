"""Tests for the SQLite layer. Each test runs against a temporary database."""

from pathlib import Path

import pytest

import db


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    db.init_db()
    return path


def _count(table: str) -> int:
    conn = db.get_connection()
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        conn.close()


def test_init_db_creates_all_tables(temp_db: Path) -> None:
    conn = db.get_connection()
    names = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"projects", "vendors", "equipment_items", "fum_items"} <= names


def test_init_db_is_idempotent(temp_db: Path) -> None:
    db.insert_project({"name": "P1"})
    db.init_db()
    assert _count("projects") == 1


def test_equipment_total_capacity_is_quantity_times_capacity(temp_db: Path) -> None:
    db.insert_project({"name": "P1"})
    db.insert_vendor({"project_id": 1, "name": "V1"})
    db.insert_equipment(
        {"project_id": 1, "vendor_id": 1, "equipment_name": "Puller", "quantity_offered": 10, "capacity_per_tool": 2.5}
    )
    conn = db.get_connection()
    total = conn.execute("SELECT total_capacity FROM equipment_items").fetchone()[0]
    conn.close()
    assert total == pytest.approx(25.0)


def test_equipment_total_capacity_is_null_when_quantity_missing(temp_db: Path) -> None:
    db.insert_project({"name": "P1"})
    db.insert_vendor({"project_id": 1, "name": "V1"})
    db.insert_equipment({"project_id": 1, "vendor_id": 1, "equipment_name": "Saw", "capacity_per_tool": 2.5})
    conn = db.get_connection()
    total = conn.execute("SELECT total_capacity FROM equipment_items").fetchone()[0]
    conn.close()
    assert total is None


def test_insert_is_safe_against_sql_injection_text(temp_db: Path) -> None:
    hostile = "x'); DROP TABLE projects;--"
    db.insert_project({"name": hostile})
    conn = db.get_connection()
    stored = conn.execute("SELECT name FROM projects").fetchone()[0]
    conn.close()
    assert stored == hostile
    assert _count("projects") == 1


def test_fum_row_round_trip(temp_db: Path) -> None:
    db.insert_project({"name": "P1"})
    db.insert_vendor({"project_id": 1, "name": "V1"})
    db.insert_equipment({"project_id": 1, "vendor_id": 1, "equipment_name": "Puller"})
    db.insert_fum({"project_id": 1, "vendor_id": 1, "equipment_item_id": 1, "avg_power_kw": 80.0, "argon_slpm": 60.0})
    conn = db.get_connection()
    row = conn.execute("SELECT avg_power_kw, argon_slpm, pcw_m3h FROM fum_items").fetchone()
    conn.close()
    assert (row["avg_power_kw"], row["argon_slpm"], row["pcw_m3h"]) == (80.0, 60.0, None)

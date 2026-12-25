"""Quality gate for the ingot and wafer technology-watch reference table.

The table is only useful for bid analysis if every row can be traced to a dated source
and carries an explicit source type. These tests enforce that.
"""

import csv
from datetime import date
from pathlib import Path

import pytest

CSV_PATH = Path(__file__).resolve().parent.parent / "reference" / "ingot_wafer_tech_watch_2026.csv"

REQUIRED_COLUMNS = [
    "id",
    "area",
    "topic",
    "finding",
    "value",
    "unit",
    "stated_by",
    "source_type",
    "source_url",
    "published",
    "in_window",
    "verification",
]
ALLOWED_AREAS = {
    "Crystal growth",
    "Consumables and utilities",
    "Wafering",
    "Benchmarks",
    "Alternative routes",
    "Build-out and policy",
}
ALLOWED_SOURCE_TYPES = {
    "Vendor claim",
    "Manufacturer claim",
    "Industry roadmap",
    "Analyst",
    "Peer-reviewed",
    "Trade press",
    "Regulator",
}
ALLOWED_VERIFICATION = {"Opened", "Secondary summary", "Search snippet", "Abstract only"}
WINDOW_START = date(2025, 12, 1)
WINDOW_END = date(2026, 12, 31)
MIN_ROWS = 40
MIN_IN_WINDOW_SHARE = 0.80


def _parse_published(text: str) -> date:
    """Accept YYYY-MM-DD, YYYY-MM or YYYY. Missing parts default to the first day or month."""
    parts = [int(p) for p in text.split("-")]
    while len(parts) < 3:
        parts.append(1)
    return date(parts[0], parts[1], parts[2])


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_columns_match_schema(rows: list[dict[str, str]]) -> None:
    assert list(rows[0].keys()) == REQUIRED_COLUMNS


def test_minimum_number_of_findings(rows: list[dict[str, str]]) -> None:
    assert len(rows) >= MIN_ROWS


def test_ids_are_unique(rows: list[dict[str, str]]) -> None:
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))


def test_every_row_has_finding_source_and_date(rows: list[dict[str, str]]) -> None:
    for row in rows:
        assert row["finding"].strip(), row["id"]
        assert row["stated_by"].strip(), row["id"]
        assert row["source_url"].startswith(("https://", "http://")), row["id"]
        _parse_published(row["published"])


def test_controlled_vocabulary(rows: list[dict[str, str]]) -> None:
    for row in rows:
        assert row["area"] in ALLOWED_AREAS, row["id"]
        assert row["source_type"] in ALLOWED_SOURCE_TYPES, row["id"]
        assert row["in_window"] in {"yes", "no"}, row["id"]
        assert row["verification"] in ALLOWED_VERIFICATION, row["id"]


def test_in_window_flag_matches_publication_date(rows: list[dict[str, str]]) -> None:
    for row in rows:
        published = _parse_published(row["published"])
        expected = "yes" if WINDOW_START <= published <= WINDOW_END else "no"
        assert row["in_window"] == expected, row["id"]


def test_share_of_findings_inside_window(rows: list[dict[str, str]]) -> None:
    inside = sum(1 for row in rows if row["in_window"] == "yes")
    assert inside / len(rows) >= MIN_IN_WINDOW_SHARE


def test_value_and_unit_come_together(rows: list[dict[str, str]]) -> None:
    for row in rows:
        if row["value"].strip():
            assert row["unit"].strip(), f"{row['id']}: value without unit"

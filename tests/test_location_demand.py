"""Verify location demand and coverage using independent small examples."""

from pathlib import Path
import sqlite3

import pytest


QUERY = (Path(__file__).resolve().parents[1] / "sql" / "location_demand.sql").read_text(
    encoding="utf-8"
)


@pytest.fixture
def database():
    db = sqlite3.connect(":memory:")
    db.executescript(
        """CREATE TABLE picking_records (
            location_code TEXT NOT NULL, wave_number TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity >= 0)
        );
        CREATE TABLE locations (
            location_code TEXT NOT NULL PRIMARY KEY,
            x INTEGER NOT NULL DEFAULT 0,
            y INTEGER NOT NULL DEFAULT 0,
            z INTEGER NOT NULL DEFAULT 0
        );"""
    )
    yield db
    db.close()


@pytest.mark.parametrize("picks,master,expected", [
    ([], [], []),
    ([], ["L1"], []),
    ([("L1", "W1", 3)], [], [("L1", 3, 1, 100.0, "unmatched")]),
    ([("L1", "W1", 3)], ["L1"], [("L1", 3, 1, 100.0, "matched")]),
    ([("L1", "W1", 2), ("L1", "W1", 2)], ["L1"], [("L1", 4, 1, 100.0, "matched")]),
    ([("L1", "W1", 1), ("L1", "W2", 1)], ["L1"], [("L1", 2, 2, 100.0, "matched")]),
    ([("L1", "W1", 1), ("L2", "W2", 3)], ["L1"],
     [("L2", 3, 1, 75.0, "unmatched"), ("L1", 1, 1, 25.0, "matched")]),
    ([("L1", "SHARED", 1), ("L2", "SHARED", 1)], ["L1", "L2"],
     [("L1", 1, 1, 50.0, "matched"), ("L2", 1, 1, 50.0, "matched")]),
    ([("L2", "W2", 0), ("L1", "W1", 0)], ["L1"],
     [("L1", 0, 1, None, "matched"), ("L2", 0, 1, None, "unmatched")]),
    ([("L2", "W2", 0), ("L1", "W1", 2)], ["L1"],
     [("L1", 2, 1, 100.0, "matched"), ("L2", 0, 1, 0.0, "unmatched")]),
    ([("L1", "W1", 2), ("L1", "W2", 0)], ["L1"], [("L1", 2, 2, 100.0, "matched")]),
    ([("C", "W3", 1), ("A", "W1", 1), ("B", "W2", 1)], ["A", "C"],
     [("A", 1, 1, 100 / 3, "matched"), ("B", 1, 1, 100 / 3, "unmatched"),
      ("C", 1, 1, 100 / 3, "matched")]),
    ([("2", "W2", 1), ("10", "W1", 1)], ["2", "10"],
     [("10", 1, 1, 50.0, "matched"), ("2", 1, 1, 50.0, "matched")]),
    ([("a", "W2", 1), ("A", "W1", 1)], ["A"],
     [("A", 1, 1, 50.0, "matched"), ("a", 1, 1, 50.0, "unmatched")]),
    ([("L1", "W1", 1)], ["L1", "UNUSED"], [("L1", 1, 1, 100.0, "matched")]),
], ids=[
    "both_empty", "no_assignments_with_master", "all_unmatched", "matched_nonunit_quantity",
    "retain_exact_repeats", "multiple_waves_per_code", "unmatched_units_in_denominator",
    "shared_wave_counts_per_location", "all_zero_assignments", "retain_zero_quantity_code",
    "zero_record_establishes_wave_presence", "fractional_shares_and_mixed_coverage",
    "text_code_tie_sorting", "case_sensitive_code_matching", "unused_master_code_not_reported",
])
def test_location_demand_contract(database, picks, master, expected):
    database.executemany("INSERT INTO picking_records VALUES (?, ?, ?)", picks)
    database.executemany("INSERT INTO locations (location_code) VALUES (?)",
                         [(code,) for code in master])
    before = database.total_changes
    database.execute("PRAGMA query_only = ON")
    cursor = database.execute(QUERY)
    assert [column[0] for column in cursor.description] == [
        "location_code", "assigned_units", "wave_count", "assigned_unit_pct", "location_status",
    ]
    result = cursor.fetchall()
    assert len(result) == len(expected)
    for actual, wanted in zip(result, expected):
        assert actual[:3] == wanted[:3]
        assert actual[4] == wanted[4]
        if wanted[3] is None:
            assert actual[3] is None
        else:
            assert actual[3] == pytest.approx(wanted[3], rel=1e-12, abs=1e-12)
    assert len(result) == len({row[0] for row in picks})
    assert sum(row[1] for row in result) == sum(row[2] for row in picks)
    if sum(row[2] for row in picks) > 0:
        assert sum(row[3] for row in result) == pytest.approx(100.0)
    else:
        assert all(row[3] is None for row in result)
    assert database.total_changes == before


def test_distinct_codes_with_same_coordinates_remain_separate(database):
    database.executemany(
        "INSERT INTO locations VALUES (?, ?, ?, ?)",
        [("L1", 1, 2, 3), ("L2", 1, 2, 3)],
    )
    database.executemany(
        "INSERT INTO picking_records VALUES (?, ?, ?)",
        [("L1", "W1", 2), ("L2", "W1", 3)],
    )
    database.execute("PRAGMA query_only = ON")
    assert database.execute(QUERY).fetchall() == [
        ("L2", 3, 1, 60.0, "matched"), ("L1", 2, 1, 40.0, "matched"),
    ]

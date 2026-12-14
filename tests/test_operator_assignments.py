"""Check assignment totals and shares with small independent source-free fixtures."""

from pathlib import Path
import sqlite3

import pytest


QUERY = (Path(__file__).resolve().parents[1] / "sql" / "operator_assignments.sql").read_text(
    encoding="utf-8"
)


@pytest.fixture
def database():
    db = sqlite3.connect(":memory:")
    db.execute(
        """CREATE TABLE picking_records (
            operator_label TEXT NOT NULL, wave_number TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity >= 0),
            location_code TEXT NOT NULL DEFAULT 'UNKNOWN'
        )"""
    )
    yield db
    db.close()


@pytest.mark.parametrize("rows,expected", [
    ([], []),
    ([("A", "W1", 3)], [("A", 3, 1, 100.0)]),
    ([("A", "W1", 2), ("A", "W1", 3)], [("A", 5, 1, 100.0)]),
    ([("A", "W1", 1), ("A", "W1", 1)], [("A", 2, 1, 100.0)]),
    ([("A", "W1", 2), ("A", "W2", 2)], [("A", 4, 2, 100.0)]),
    ([("A", "SHARED", 1), ("B", "SHARED", 3)],
     [("B", 3, 1, 75.0), ("A", 1, 1, 25.0)]),
    ([("Operator_2", "W1", 2), ("Operator_10", "W2", 2)],
     [("Operator_10", 2, 1, 50.0), ("Operator_2", 2, 1, 50.0)]),
    ([("A", "W1", 0)], [("A", 0, 1, None)]),
    ([("B", "W2", 0), ("A", "W1", 0)], [("A", 0, 1, None), ("B", 0, 1, None)]),
    ([("B", "W2", 0), ("A", "W1", 2)], [("A", 2, 1, 100.0), ("B", 0, 1, 0.0)]),
    ([("A", "W1", 1), ("A", "W2", 0)], [("A", 1, 2, 100.0)]),
    ([("C", "W3", 1), ("A", "W1", 1), ("B", "W2", 1)],
     [("A", 1, 1, 100 / 3), ("B", 1, 1, 100 / 3), ("C", 1, 1, 100 / 3)]),
    ([("a", "W1", 1), ("A", "W2", 1)], [("A", 1, 1, 50.0), ("a", 1, 1, 50.0)]),
], ids=[
    "empty_input", "units_not_row_count", "multiple_records_one_wave", "preserve_exact_repeats",
    "one_label_multiple_waves", "shared_wave_counts_per_label", "text_label_tie_sorting",
    "single_zero_label", "all_zero_assignments", "zero_label_with_positive_total",
    "zero_record_establishes_wave_presence", "fractional_shares", "case_sensitive_labels",
])
def test_operator_assignment_contract(database, rows, expected):
    database.executemany(
        "INSERT INTO picking_records (operator_label, wave_number, quantity) VALUES (?, ?, ?)", rows,
    )
    before = database.total_changes
    database.execute("PRAGMA query_only = ON")
    cursor = database.execute(QUERY)
    assert [column[0] for column in cursor.description] == [
        "operator_label", "assigned_units", "wave_count", "assigned_share_pct",
    ]
    result = cursor.fetchall()
    assert len(result) == len(expected)
    for actual, wanted in zip(result, expected):
        assert actual[:3] == wanted[:3]
        if wanted[3] is None:
            assert actual[3] is None
        else:
            assert actual[3] == pytest.approx(wanted[3], rel=1e-12, abs=1e-12)
    assert len(result) == len({row[0] for row in rows})
    assert sum(row[1] for row in result) == sum(row[2] for row in rows)
    if sum(row[2] for row in rows) > 0:
        assert sum(row[3] for row in result) == pytest.approx(100.0)
    else:
        assert all(row[3] is None for row in result)
    assert database.total_changes == before


def test_location_codes_do_not_exclude_assigned_units(database):
    database.executemany(
        "INSERT INTO picking_records VALUES (?, ?, ?, ?)",
        [("A", "W1", 2, "KNOWN"), ("A", "W1", 3, "UNKNOWN")],
    )
    database.execute("PRAGMA query_only = ON")
    assert database.execute(QUERY).fetchall() == [("A", 5, 1, 100.0)]

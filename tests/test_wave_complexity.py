"""Verify workload SQL with small independent fixtures, without source downloads."""

from pathlib import Path
import sqlite3

import pytest


QUERY = (Path(__file__).resolve().parents[1] / "sql" / "wave_complexity.sql").read_text(
    encoding="utf-8"
)


@pytest.fixture
def database():
    db = sqlite3.connect(":memory:")
    db.execute(
        """CREATE TABLE picking_records (
            wave_number TEXT NOT NULL, quantity INTEGER NOT NULL,
            reference TEXT NOT NULL, location_code TEXT NOT NULL,
            size_raw TEXT NOT NULL DEFAULT ''
        )"""
    )
    yield db
    db.close()


@pytest.mark.parametrize("rows,expected", [
    ([], []),
    ([("W1", 3, "P1", "L1")], [("W1", 3, 1, 1)]),
    ([("W1", 2, "P1", "L1"), ("W1", 2, "P1", "L1")], [("W1", 4, 1, 1)]),
    ([("W1", 1, "P1", "L1"), ("W1", 1, "P1", "UNKNOWN")], [("W1", 2, 1, 2)]),
    ([("W1", 1, "P1", "L1"), ("W1", 1, "P2", "L1")], [("W1", 2, 2, 1)]),
    ([("W1", 2, "P1", "L1"), ("W1", 0, "P2", "L2"),
      ("W0", 0, "P3", "L3")], [("W1", 2, 2, 2), ("W0", 0, 1, 1)]),
    ([("W1", 1, "P1", "L1"), ("W2", 1, "P1", "L1")],
     [("W1", 1, 1, 1), ("W2", 1, 1, 1)]),
    ([("B", 2, "P1", "L1"), ("A", 2, "P1", "L1"), ("C", 5, "P1", "L1")],
     [("C", 5, 1, 1), ("A", 2, 1, 1), ("B", 2, 1, 1)]),
    ([("2", 1, "P1", "L1"), ("10", 1, "P1", "L1"), ("001", 1, "P1", "L1")],
     [("001", 1, 1, 1), ("10", 1, 1, 1), ("2", 1, 1, 1)]),
], ids=[
    "empty_input", "sum_units_not_rows", "retain_repeated_records",
    "include_unmatched_locations", "distinct_products_per_location",
    "retain_zero_quantity_variety", "counts_scoped_to_wave",
    "units_descending_then_wave_ascending", "preserve_text_identifiers",
])
def test_wave_workload_measures(database, rows, expected):
    database.executemany(
        """INSERT INTO picking_records (wave_number, quantity, reference, location_code)
           VALUES (?, ?, ?, ?)""", rows,
    )
    before = database.total_changes
    database.execute("PRAGMA query_only = ON")
    cursor = database.execute(QUERY)
    assert [column[0] for column in cursor.description] == [
        "wave_number", "assigned_units", "distinct_products", "distinct_locations",
    ]
    result = cursor.fetchall()
    assert result == expected
    assert len(result) == len({row[0] for row in rows})
    assert sum(row[1] for row in result) == sum(row[1] for row in rows)
    assert database.total_changes == before


def test_product_count_is_reference_level_not_size_variant(database):
    database.executemany(
        "INSERT INTO picking_records VALUES (?, ?, ?, ?, ?)",
        [("W1", 1, "P1", "L1", "9.5"), ("W1", 1, "P1", "L1", "10.0")],
    )
    database.execute("PRAGMA query_only = ON")
    assert database.execute(QUERY).fetchall() == [("W1", 2, 1, 1)]

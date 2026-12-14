"""Check recorded product-demand measures with independent small examples."""

from pathlib import Path
import sqlite3

import pytest


QUERY = (Path(__file__).resolve().parents[1] / "sql" / "product_demand.sql").read_text(
    encoding="utf-8"
)


@pytest.fixture
def database():
    db = sqlite3.connect(":memory:")
    db.execute(
        """CREATE TABLE order_records (
            reference TEXT NOT NULL, quantity INTEGER NOT NULL CHECK (quantity >= 0),
            order_number TEXT NOT NULL, size_raw TEXT NOT NULL DEFAULT ''
        )"""
    )
    yield db
    db.close()


@pytest.mark.parametrize("rows,expected", [
    ([], []),
    ([("A", 3, "O1")], [("A", 3, 1, 100.0)]),
    ([("A", 2, "O1"), ("A", 3, "O1")], [("A", 5, 1, 100.0)]),
    ([("A", 2, "O1"), ("A", 2, "O1")], [("A", 4, 1, 100.0)]),
    ([("A", 2, "O1"), ("B", 6, "O1")], [("B", 6, 1, 75.0), ("A", 2, 1, 25.0)]),
    ([("A", 2, "O1"), ("A", 3, "O2"), ("B", 5, "O3")],
     [("A", 5, 2, 50.0), ("B", 5, 1, 50.0)]),
    ([("A", 0, "O1")], [("A", 0, 1, None)]),
    ([("B", 0, "O2"), ("A", 0, "O1")], [("A", 0, 1, None), ("B", 0, 1, None)]),
    ([("B", 0, "O2"), ("A", 5, "O1")], [("A", 5, 1, 100.0), ("B", 0, 1, 0.0)]),
    ([("A", 1, "O1"), ("A", 0, "O2")], [("A", 1, 2, 100.0)]),
    ([("C", 1, "O3"), ("A", 1, "O1"), ("B", 1, "O2")],
     [("A", 1, 1, 100 / 3), ("B", 1, 1, 100 / 3), ("C", 1, 1, 100 / 3)]),
    ([("2", 1, "O2"), ("10", 1, "O1"), ("001", 1, "O3")],
     [("001", 1, 1, 100 / 3), ("10", 1, 1, 100 / 3), ("2", 1, 1, 100 / 3)]),
    ([("a", 1, "O2"), ("A", 1, "O1")], [("A", 1, 1, 50.0), ("a", 1, 1, 50.0)]),
    ([("A", 1, "001"), ("A", 1, "1")], [("A", 2, 2, 100.0)]),
], ids=[
    "empty_input", "single_product", "multiple_lines_one_order", "preserve_exact_repeats",
    "one_order_multiple_products", "multiple_orders_and_tie_sorting", "single_zero_product",
    "all_zero_demand", "zero_product_with_positive_total", "zero_row_counts_as_order_presence",
    "fractional_shares", "text_reference_ties", "case_sensitive_references",
    "text_order_identifiers",
])
def test_product_demand_contract(database, rows, expected):
    database.executemany(
        "INSERT INTO order_records (reference, quantity, order_number) VALUES (?, ?, ?)", rows,
    )
    before = database.total_changes
    database.execute("PRAGMA query_only = ON")
    cursor = database.execute(QUERY)
    assert [column[0] for column in cursor.description] == [
        "reference", "ordered_units", "order_count", "demand_share_pct",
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
    assert sum(row[1] for row in result) == sum(row[1] for row in rows)
    if sum(row[1] for row in rows) > 0:
        assert sum(row[3] for row in result) == pytest.approx(100.0)
    else:
        assert all(row[3] is None for row in result)
    assert database.total_changes == before


def test_sizes_remain_combined_at_reference_grain(database):
    database.executemany(
        "INSERT INTO order_records VALUES (?, ?, ?, ?)",
        [("A", 2, "O1", "95"), ("A", 3, "O1", "105")],
    )
    database.execute("PRAGMA query_only = ON")
    assert database.execute(QUERY).fetchall() == [("A", 5, 1, 100.0)]

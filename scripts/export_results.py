"""Export validated SQL results: python -B -m scripts.export_results.

Create five CSVs plus a manifest in a fresh output folder. Use --output-dir for
another export set; existing folders are never overwritten or appended to.
"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import tempfile

from scripts.check_relationships import check_relationships


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQL_DIRECTORY = PROJECT_ROOT / "sql"
DEFAULT_DATABASE = PROJECT_ROOT / "data" / "warehouse.sqlite"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "analysis"
EXPORT_COLUMNS = {
    "wave_reconciliation": (
        "shared_wave_count", "equal_quantity_wave_count", "unequal_quantity_wave_count",
        "reconciliation_rate_pct", "order_only_wave_count", "picking_only_wave_count",
    ),
    "wave_complexity": ("wave_number", "assigned_units", "distinct_products", "distinct_locations"),
    "product_demand": ("reference", "ordered_units", "order_count", "demand_share_pct"),
    "operator_assignments": ("operator_label", "assigned_units", "wave_count", "assigned_share_pct"),
    "location_demand": ("location_code", "assigned_units", "wave_count", "assigned_unit_pct", "location_status"),
}
TEXT_COLUMNS = {
    "wave_reconciliation": [], "wave_complexity": ["wave_number"],
    "product_demand": ["reference"], "operator_assignments": ["operator_label"],
    "location_demand": ["location_code", "location_status"],
}


def _source_controls(connection, checks):
    """Independent count and total controls, not new business calculations."""
    order_units = connection.execute("SELECT COALESCE(sum(quantity), 0) FROM order_records").fetchone()[0]
    picking_units = connection.execute("SELECT COALESCE(sum(quantity), 0) FROM picking_records").fetchone()[0]
    expected_rows = {
        "wave_reconciliation": 1,
        "wave_complexity": checks["wave_coverage"]["picking_waves"],
    }
    for name, table, key in (
        ("product_demand", "order_records", "reference"),
        ("operator_assignments", "picking_records", "operator_label"),
        ("location_demand", "picking_records", "location_code"),
    ):
        # Identifiers are fixed project constants, never command-line input.
        expected_rows[name] = connection.execute(
            f"SELECT count(DISTINCT {key}) FROM {table}"
        ).fetchone()[0]
    unmatched_units = connection.execute(
        """SELECT COALESCE(sum(p.quantity), 0) FROM picking_records AS p
           WHERE NOT EXISTS (
               SELECT 1 FROM locations AS l WHERE l.location_code = p.location_code
           )"""
    ).fetchone()[0]
    return {
        "order_units": order_units, "picking_units": picking_units,
        "unmatched_location_units": unmatched_units, "expected_rows": expected_rows,
    }


def _validate_result(name, rows, controls, checks):
    """Reject incomplete exports; do not sum nonadditive order/wave counts."""
    if len(rows) != controls["expected_rows"][name]:
        raise ValueError(f"{name}: exported row count does not reconcile")
    records = [dict(zip(EXPORT_COLUMNS[name], row)) for row in rows]
    if name == "wave_reconciliation":
        row = records[0]
        coverage = checks["wave_coverage"]
        for column, expected in (
            ("shared_wave_count", coverage["shared_waves"]),
            ("order_only_wave_count", coverage["order_only_waves"]),
            ("picking_only_wave_count", coverage["picking_only_waves"]),
        ):
            if row[column] != expected:
                raise ValueError(f"{name}: {column} does not reconcile")
        equal = row["equal_quantity_wave_count"]
        unequal = row["unequal_quantity_wave_count"]
        shared = row["shared_wave_count"]
        if equal < 0 or unequal < 0 or equal + unequal != shared:
            raise ValueError(f"{name}: comparison counts do not reconcile")
        expected_rate = 100.0 * equal / shared if shared else None
        actual_rate = row["reconciliation_rate_pct"]
        if ((expected_rate is None and actual_rate is not None)
                or (expected_rate is not None and (actual_rate is None
                    or not math.isclose(actual_rate, expected_rate, rel_tol=1e-12)))):
            raise ValueError(f"{name}: percentage does not reconcile")
        return

    if len({row[0] for row in rows}) != len(rows):
        raise ValueError(f"{name}: duplicate output identifiers")
    unit_column = "ordered_units" if name == "product_demand" else "assigned_units"
    expected_units = controls["order_units"] if name == "product_demand" else controls["picking_units"]
    if sum(row[unit_column] for row in records) != expected_units:
        raise ValueError(f"{name}: exported units do not reconcile")
    percentage_columns = [column for column in EXPORT_COLUMNS[name] if column.endswith("_pct")]
    for column in percentage_columns:
        values = [row[column] for row in records]
        if expected_units == 0:
            if any(value is not None for value in values):
                raise ValueError(f"{name}: zero-total percentages must be NULL")
        elif (any(value is None or not math.isfinite(value) or not 0 <= value <= 100 for value in values)
              or not math.isclose(math.fsum(values), 100.0, abs_tol=1e-9, rel_tol=0)):
            raise ValueError(f"{name}: percentages do not reconcile to 100")
    if name == "location_demand":
        if any(row["location_status"] not in ("matched", "unmatched") for row in records):
            raise ValueError(f"{name}: unknown location status")
        unmatched = [row for row in records if row["location_status"] == "unmatched"]
        if (len(unmatched) != checks["location_coverage"]["unmatched_codes"]
                or sum(row["assigned_units"] for row in unmatched) != controls["unmatched_location_units"]):
            raise ValueError(f"{name}: unmatched coverage does not reconcile")


def export_results(database_path=DEFAULT_DATABASE, output_directory=DEFAULT_OUTPUT) -> dict:
    """Read one database snapshot and publish a new CSV bundle after validation.

    SQL files remain the calculation source. The manifest records registered
    loader metadata; it does not recheck today's raw files or prove provenance.
    CSV cannot enforce import types: use its text-column metadata during import.
    Folder publication is validated on Windows, matching the project's setup.
    """
    database_path = Path(database_path).resolve()
    output_directory = Path(output_directory).resolve()
    if output_directory.is_relative_to((PROJECT_ROOT / "data" / "raw").resolve()):
        raise ValueError("Export output must be outside data/raw")
    if output_directory.exists():
        raise FileExistsError(f"Output already exists: {output_directory}. Choose a new --output-dir.")
    if not database_path.is_file():
        raise FileNotFoundError(f"Database does not exist: {database_path}")

    connection = sqlite3.connect(database_path.as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA query_only = ON")
        connection.execute("BEGIN")  # One read snapshot for checks, metadata, and all five queries.
        checks = check_relationships(connection)
        if checks["status"] == "error":
            raise ValueError("Relationship checks failed: " + ", ".join(checks["errors"]))
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        controls = _source_controls(connection, checks)
        sources = [
            dict(zip(("file_name", "sha256", "size_bytes", "record_count"), row))
            for row in connection.execute(
                "SELECT file_name,sha256,size_bytes,record_count FROM source_files ORDER BY file_name"
            )
        ]
        manifest = {
            "format_version": 1, "wave_reconciliation_contract_version": 1, "database_file": database_path.name,
            "scope": "Complete loaded snapshot; original query exclusions apply; no size mapping.",
            "csv_format": {
                "encoding": "utf-8", "delimiter": ",", "null": "empty field",
                "percentages": "Numeric 0-100, unrounded; divide by 100 before percentage formatting.",
                "identifier_import": "Preserve the listed text columns; CSV itself has no type schema.",
            },
            "integrity_check": "ok", "relationship_checks": checks,
            "source_files": sources, "reconciliation_controls": controls, "exports": [],
        }
        output_directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="warehouse-export-", dir=output_directory.parent) as folder:
            staged = Path(folder) / "analysis"
            staged.mkdir()
            for name, expected_columns in EXPORT_COLUMNS.items():
                sql_bytes = (SQL_DIRECTORY / f"{name}.sql").read_bytes()
                cursor = connection.execute(sql_bytes.decode("utf-8-sig"))
                columns = tuple(column[0] for column in cursor.description)
                if columns != expected_columns:
                    raise ValueError(f"{name}: unexpected output columns")
                rows = cursor.fetchall()
                _validate_result(name, rows, controls, checks)
                path = staged / f"{name}.csv"
                with path.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.writer(handle)
                    writer.writerow(columns)
                    writer.writerows(rows)  # csv.writer serializes None as an empty field.
                with path.open(encoding="utf-8", newline="") as handle:
                    saved = list(csv.reader(handle))
                expected = [list(columns)] + [
                    ["" if value is None else str(value) for value in row] for row in rows
                ]
                if saved != expected:
                    raise ValueError(f"{name}: saved CSV does not match query results")
                manifest["exports"].append({
                    "file_name": path.name, "row_count": len(rows), "columns": list(columns),
                    "text_columns": TEXT_COLUMNS[name],
                    "sql_file": f"sql/{name}.sql", "sql_sha256": hashlib.sha256(sql_bytes).hexdigest(),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                })
            (staged / "manifest.json").write_text(
                json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
            # A failure before this point publishes no CSV bundle.
            if output_directory.exists():
                raise FileExistsError(f"Output appeared during export: {output_directory}")
            staged.rename(output_directory)
    finally:
        connection.close()  # End the read transaction without writing to the database.
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        manifest = export_results(args.database, args.output_dir)
    except (OSError, ValueError, TypeError, csv.Error, sqlite3.Error) as error:
        parser.exit(1, f"Export failed: {error}\n")
    print(json.dumps({
        "output_directory": str(args.output_dir.resolve()),
        "row_counts": {item["file_name"]: item["row_count"] for item in manifest["exports"]},
        "relationship_status": manifest["relationship_checks"]["status"],
        "warnings": manifest["relationship_checks"]["warnings"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

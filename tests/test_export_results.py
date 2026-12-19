"""Verify CSV bundles, reconciliation, missing values, and failure behavior."""

import csv
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest

from scripts.build_database import build_database
from scripts import export_results as module


def make_database(tmp_path, *, zero=False, disjoint=False):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "Product.csv").write_text("Reference;ABCCOD;Sector\n001;A;PF\n", encoding="utf-8")
    (raw / "Storage_Location.csv").write_text(
        'originalLocation,position,x,y,z\nL1,"1,2,3",1,2,3\n', encoding="utf-8"
    )
    order_units, unknown_units, known_units = (0, 0, 0) if zero else (3, 2, 1)
    pick_wave = "W2" if disjoint else "W1"
    (raw / "Customer_Order.csv").write_text(
        "codCustomer;orderNumber;orderToCollect;Reference;Size (US);quantity (units);"
        "creationDate;waveNumber;operator\n"
        f"C1;O1;1;001;95;{order_units};05/01/2023 07:42;W1;Operator,01\n", encoding="utf-8"
    )
    (raw / "Picking_Wave.csv").write_text(
        "waveNumber;reference;Size (US);quantityToPick (units);locations;operator\n"
        f"{pick_wave};001;9.5;{unknown_units};UNKNOWN;Operator,01\n"
        f"{pick_wave};001;9.5;{known_units};L1;Operator,01\n", encoding="utf-8"
    )
    database = tmp_path / "warehouse # snapshot.sqlite"
    build_database(raw, database)
    return database, raw


@pytest.fixture
def source_database(tmp_path):
    return make_database(tmp_path)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def patch_query(tmp_path, monkeypatch, name, change):
    query_dir = tmp_path / "sql_copies"
    query_dir.mkdir()
    for query in module.EXPORT_COLUMNS:
        text = (module.SQL_DIRECTORY / f"{query}.sql").read_text(encoding="utf-8")
        (query_dir / f"{query}.sql").write_text(change(text) if query == name else text, encoding="utf-8")
    monkeypatch.setattr(module, "SQL_DIRECTORY", query_dir)


def test_complete_export_matches_rows_hashes_and_import_contract(source_database, tmp_path):
    database, raw = source_database
    before_db = database.read_bytes()
    before_raw = {path.name: path.read_bytes() for path in raw.iterdir()}
    output = tmp_path / "exports # first"
    report = module.export_results(database, output)
    assert sorted(p.name for p in output.iterdir()) == sorted(
        [f"{name}.csv" for name in module.EXPORT_COLUMNS] + ["manifest.json"]
    )
    assert json.loads((output / "manifest.json").read_text(encoding="utf-8")) == report
    expected_counts = {"wave_reconciliation": 1, "wave_complexity": 1,
                       "product_demand": 1, "operator_assignments": 1, "location_demand": 2}
    for item in report["exports"]:
        path = output / item["file_name"]
        name = path.stem
        assert item["row_count"] == expected_counts[name] == len(read_csv(path))
        assert item["columns"] == list(module.EXPORT_COLUMNS[name])
        assert item["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert item["sql_sha256"] == hashlib.sha256(
            (module.SQL_DIRECTORY / f"{name}.sql").read_bytes()
        ).hexdigest()
    assert read_csv(output / "product_demand.csv")[0]["reference"] == "001"
    assert read_csv(output / "operator_assignments.csv")[0]["operator_label"] == "Operator,01"
    assert report["relationship_checks"]["status"] == "warning"
    assert report["relationship_checks"]["location_coverage"]["unmatched_records"] == 1
    assert report["reconciliation_controls"]["unmatched_location_units"] == 2
    assert "001" in (output / "product_demand.csv").read_text(encoding="utf-8")
    assert database.read_bytes() == before_db
    assert {p.name: p.read_bytes() for p in raw.iterdir()} == before_raw
    assert list(tmp_path.glob("warehouse-export-*")) == []


def test_existing_output_is_untouched(source_database, tmp_path):
    database, _ = source_database
    output = tmp_path / "exports"
    module.export_results(database, output)
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    with pytest.raises(FileExistsError, match="new --output-dir"):
        module.export_results(database, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


def test_same_snapshot_produces_identical_bundles(source_database, tmp_path):
    database, _ = source_database
    first, second = tmp_path / "first", tmp_path / "second"
    module.export_results(database, first)
    module.export_results(database, second)
    assert {p.name: p.read_bytes() for p in first.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }


def test_missing_database_creates_no_output(tmp_path):
    database = tmp_path / "missing.sqlite"
    output = tmp_path / "not_created" / "exports"
    with pytest.raises(FileNotFoundError):
        module.export_results(database, output)
    assert not database.exists()
    assert not output.parent.exists()


def test_raw_output_is_rejected_after_resolving_dot_dot(source_database, tmp_path, monkeypatch):
    database, _ = source_database
    monkeypatch.setattr(module, "PROJECT_ROOT", tmp_path)
    output = tmp_path / "data" / "processed" / ".." / "raw" / "exports"
    with pytest.raises(ValueError, match="outside data/raw"):
        module.export_results(database, output)
    assert not (tmp_path / "data").exists()


def test_zero_total_percentages_are_blank_and_zero_values_remain_zero(tmp_path):
    database, _ = make_database(tmp_path, zero=True)
    output = tmp_path / "exports"
    module.export_results(database, output)
    for filename, column in [("product_demand.csv", "demand_share_pct"),
                             ("operator_assignments.csv", "assigned_share_pct"),
                             ("location_demand.csv", "assigned_unit_pct")]:
        assert all(row[column] == "" for row in read_csv(output / filename))
    assert read_csv(output / "product_demand.csv")[0]["ordered_units"] == "0"
    assert read_csv(output / "wave_reconciliation.csv")[0]["reconciliation_rate_pct"] == "100.0"


def test_no_shared_waves_exports_null_rate_with_zero_counts(tmp_path):
    database, _ = make_database(tmp_path, disjoint=True)
    output = tmp_path / "exports"
    module.export_results(database, output)
    row = read_csv(output / "wave_reconciliation.csv")[0]
    assert row["shared_wave_count"] == "0"
    assert row["equal_quantity_wave_count"] == "0"
    assert row["reconciliation_rate_pct"] == ""
    assert row["order_only_wave_count"] == row["picking_only_wave_count"] == "1"


def test_broken_relationship_prevents_publication(source_database, tmp_path):
    database, _ = source_database
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys=OFF")
        connection.execute("UPDATE picking_records SET reference='UNKNOWN'")
    before = database.read_bytes()
    output = tmp_path / "exports"
    with pytest.raises(ValueError, match="Relationship checks failed"):
        module.export_results(database, output)
    assert not output.exists()
    assert database.read_bytes() == before


@pytest.mark.parametrize("name,change,match", [
    ("wave_reconciliation", lambda s: s.replace("AS reconciliation_rate_pct", "AS wrong_name"), "columns"),
    ("wave_complexity", lambda s: s.rstrip().removesuffix(";") + " LIMIT 0;", "row count"),
    ("wave_complexity", lambda s: s.replace("SUM(quantity) AS assigned_units", "SUM(quantity) + 1 AS assigned_units"), "units"),
    ("product_demand", lambda s: s.replace("100.0 * ordered_units", "50.0 * ordered_units"), "percentages"),
    ("wave_reconciliation", lambda s: s.replace("COUNT(*) AS shared_wave_count", "COUNT(*) + 1 AS shared_wave_count"), "shared_wave_count"),
    ("location_demand", lambda s: s.replace("    t.location_code,", "    'CONSTANT' AS location_code,", 1), "identifiers"),
])
def test_bad_query_result_leaves_no_partial_bundle(source_database, tmp_path, monkeypatch, name, change, match):
    database, _ = source_database
    patch_query(tmp_path, monkeypatch, name, change)
    output = tmp_path / "exports"
    with pytest.raises(ValueError, match=match):
        module.export_results(database, output)
    assert not output.exists()
    assert list(tmp_path.glob("warehouse-export-*")) == []


def test_query_cannot_write_to_database(source_database, tmp_path, monkeypatch):
    database, _ = source_database
    patch_query(tmp_path, monkeypatch, "wave_reconciliation", lambda s: "DELETE FROM products;")
    before = database.read_bytes()
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        module.export_results(database, tmp_path / "exports")
    assert database.read_bytes() == before
    assert not (tmp_path / "exports").exists()


def test_cli_reports_success(source_database, tmp_path, capsys):
    database, _ = source_database
    output = tmp_path / "exports"
    assert module.main(["--database", str(database), "--output-dir", str(output)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["row_counts"]["wave_complexity.csv"] == 1
    assert result["relationship_status"] == "warning"


def test_cli_reports_failure_without_output(tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        module.main(["--database", str(tmp_path / "missing.sqlite"),
                     "--output-dir", str(tmp_path / "exports")])
    assert error.value.code == 1
    assert "Export failed:" in capsys.readouterr().err
    assert not (tmp_path / "exports").exists()

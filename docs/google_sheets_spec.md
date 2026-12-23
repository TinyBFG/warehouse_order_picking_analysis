# Google Sheets KPI workbook specification

Defined: December 18, 2026. Version: 1. Status: specification for review. No native Google Sheet has been created or verified in Task 22. Formula strings and pivot settings below are planned implementation requirements; native calculation, pivot behavior, and visual verification belong to Task 23.

## 1. Purpose and boundaries

Working workbook title: **Warehouse Order Demand & Picking Assignments**.

Provide a compact operational scorecard, spreadsheet calculations, two native pivot review views, and checks tracing results to the five validated SQL exports. Audience: the project author and an operations reviewer investigating recorded workload patterns.

The workbook describes incoming order records and picking assignments. It cannot establish employee efficiency, staffing fairness, picking completion, actual visits, congestion, or travel time. Operator labels remain plain source text; they are not verified identities and must not be turned into invented people contacts. Unmatched location codes are retained and labeled, not declared invalid.

All KPIs cover the complete exported snapshot. Source filter views do not redefine scorecard denominators. Do not add date/operator/location slicers or claim a live operational feed in version 1. Snapshot identity comes from the export bundle and its manifest, not an inferred picking date. No operational targets or performance traffic lights have been established.

This specification implements the [wave KPI contract](wave_reconciliation_kpi.md), [source dictionary](source_data_dictionary.md), and [provenance limitations](source_provenance.md).

## 2. Inputs, exact ranges, and import types

Use all five CSVs and `manifest.json` from **one** validated export folder. Current folder: `data/processed/analysis/`. Verify every CSV SHA-256 against that manifest before import. Do not combine files from different snapshots. The source hashes in the manifest are registered build metadata, not proof of publisher authenticity or that raw files have remained unchanged since export.

| Input CSV | Native tab | Current header-inclusive range | Data rows | Exact columns in order |
| --- | --- | --- | ---: | --- |
| `wave_reconciliation.csv` | `SQL_Wave_Check` | `A1:F2` | 1 | `shared_wave_count`, `equal_quantity_wave_count`, `unequal_quantity_wave_count`, `reconciliation_rate_pct`, `order_only_wave_count`, `picking_only_wave_count` |
| `wave_complexity.csv` | `SQL_Waves` | `A1:D9708` | 9,707 | `wave_number`, `assigned_units`, `distinct_products`, `distinct_locations` |
| `product_demand.csv` | `SQL_Products` | `A1:D209` | 208 | `reference`, `ordered_units`, `order_count`, `demand_share_pct` |
| `operator_assignments.csv` | `SQL_Operators` | `A1:D23` | 22 | `operator_label`, `assigned_units`, `wave_count`, `assigned_share_pct` |
| `location_demand.csv` | `SQL_Locations` | `A1:E1222` | 1,221 | `location_code`, `assigned_units`, `wave_count`, `assigned_unit_pct`, `location_status` |

Keep these input tabs recognizable and unchanged: no extra totals, formulas, helper columns, renamed headers, exclusions, deduplication, or rounding inside the source ranges. Retain export ordering. Use filter views for inspection; do not physically sort source rows because the ranked scorecard tables below use the SQL export order.

Import rules:

- Write identifiers and status fields as actual text values, with Plain text formatting before population. Preserve case and leading zeros. Formatting an already-converted number as text cannot recover lost zeros.
- Parse quantity and count fields as integers and percentage fields as numeric decimals. Number formatting alone does not convert imported text into numbers.
- A blank exported percentage is a genuinely empty input cell, not zero, the text `NULL`, or a formula returning an empty string.
- Keep SQL percentage inputs on their original 0-100 scale. Source percentage columns use a numeric format such as `0.000000`, with a header note explaining the scale. Do not apply a percentage format directly to these inputs.
- Scorecard percentage formulas return fractions on a 0-1 scale and use `0.00%`. Divide an imported SQL percentage by 100 exactly once when comparing it with a scorecard fraction.
- Other numeric source columns use `#,##0`; text columns remain Plain text.

At creation and refresh, size each source tab to exactly one header row plus its imported row count. The fixed ranges here describe this snapshot, not permanent capacities. Update tab dimensions, named ranges, formulas, and pivot sources together when row counts change; never append a new export beneath the old one.

## 3. Workbook tabs and calculation ownership

Create nine tabs, in this order:

| Tab | Role |
| --- | --- |
| `Scorecard` | First/opening tab; headline formulas and three source-linked top-ten tables. This simple sheet combines the workbook build and its main output. |
| `Pivots` | Two native review views: location-master coverage and assigned-units-per-wave distribution. |
| `Checks` | Independent diagnostics against SQL, manifest controls, and pivot totals. No scorecard calculation depends on this tab. |
| `Start_Here` | Snapshot metadata, import conventions, limitations, and refresh procedure. |
| `SQL_Wave_Check` | Immutable imported SQL summary. |
| `SQL_Waves` | Immutable imported wave-level results. |
| `SQL_Products` | Immutable imported reference-level results. |
| `SQL_Operators` | Immutable imported label-level results. |
| `SQL_Locations` | Immutable imported location-level results. |

Do not hide audit or input tabs. Protect source/formula areas against accidental edits while preserving the owner's ability to refresh them. Protection is an editing aid, not a security guarantee.

## 4. Named ranges

Use these names exactly. They exclude headers and contain no extra blank rows. The implementation must create or resize them from the manifest rather than assume these endpoints are permanent.

| Name | Current range |
| --- | --- |
| `WaveIds` | `SQL_Waves!A2:A9708` |
| `WaveUnits` | `SQL_Waves!B2:B9708` |
| `WaveProducts` | `SQL_Waves!C2:C9708` |
| `WaveLocations` | `SQL_Waves!D2:D9708` |
| `ProductRefs` | `SQL_Products!A2:A209` |
| `ProductUnits` | `SQL_Products!B2:B209` |
| `ProductOrders` | `SQL_Products!C2:C209` |
| `ProductSqlPct` | `SQL_Products!D2:D209` |
| `OperatorLabels` | `SQL_Operators!A2:A23` |
| `OperatorUnits` | `SQL_Operators!B2:B23` |
| `OperatorWaves` | `SQL_Operators!C2:C23` |
| `OperatorSqlPct` | `SQL_Operators!D2:D23` |
| `LocationCodes` | `SQL_Locations!A2:A1222` |
| `LocationUnits` | `SQL_Locations!B2:B1222` |
| `LocationWaves` | `SQL_Locations!C2:C1222` |
| `LocationSqlPct` | `SQL_Locations!D2:D1222` |
| `LocationStatus` | `SQL_Locations!E2:E1222` |
| `WaveSizeValues` | `Pivots!E5:E34` after the native pivot exists |
| `WaveSizeCounts` | `Pivots!F5:F34` after the native pivot exists |

The last two ranges currently contain 30 distinct unit sizes, 1 through 30. On refresh, their length must equal the number of distinct numeric values in `WaveUnits`; determine the new pivot extent rather than retaining row 34 automatically.

## 5. Start_Here: snapshot metadata and controls

Store manifest values as labeled inputs here, not as invented observations. Keep hashes and paths as text. Record the actual Task 23 import time in America/Chicago; do not claim that it is the picking observation period.

| Cells | Content |
| --- | --- |
| `A1` | Refresh and source guide |
| `A2:B2` | Scope label and `manifest.scope` |
| `A3:B3` | Export bundle location |
| `A4:B4` | Manifest format version: currently 1 |
| `A5:B5` | Wave KPI contract version: currently 1 |
| `A6:B6` | Actual import timestamp, blank until implementation |
| `A8:E8` | Headers: export name, expected data rows, CSV SHA-256, SQL path, SQL SHA-256 |
| `A9:E13` | Manifest exports in order: wave reconciliation, waves, products, operators, locations |
| `A16:D16` | Source file headers: filename, SHA-256, bytes, record count |
| `A17:D20` | Four manifest source files in their recorded order |
| `A23:C23` | Control, value, meaning |
| `A37:B37` | Warning code, plain-language explanation |
| `A38:B39` | Current two warnings; resize this area if later manifests differ |
| `A43` onward | Refresh steps and interpretation notes from sections 1, 2, 10, and 11 |

Control values in column B:

| Cell | Manifest field | Current value |
| --- | --- | ---: |
| `B24` | `reconciliation_controls.order_units` | 228,195 |
| `B25` | `reconciliation_controls.picking_units` | 215,192 |
| `B26` | `reconciliation_controls.unmatched_location_units` | 23,609 |
| `B27` | `relationship_checks.wave_coverage.shared_waves` | 9,707 |
| `B28` | `relationship_checks.wave_coverage.order_only_waves` | 77 |
| `B29` | `relationship_checks.wave_coverage.picking_only_waves` | 0 |
| `B30` | `relationship_checks.location_coverage.unmatched_codes` | 22 |
| `B31` | `integrity_check` | `ok` |
| `B32` | `relationship_checks.status` | `warning` |
| `B33` | `relationship_checks.wave_coverage.order_waves` | 9,784 |
| `B34` | `relationship_checks.wave_coverage.picking_waves` | 9,707 |

Current expected row counts are in `B9:B13`: 1; 9,707; 208; 22; 1,221. These are refresh inputs copied from the manifest, not constants to embed in KPI formulas.

## 6. Scorecard layout and exact formulas

Use English function names, comma argument separators, and United States workbook locale. Set the workbook timezone to America/Chicago. `A1` holds the title; `A2` explains that results describe the complete imported snapshot and that filter views do not change the KPI scope. Put Metric / Value / Unit / Interpretation headers in `A4:D4`.

| Value cell | Metric | Formula | Current expected value |
| --- | --- | --- | ---: |
| `B5` | Recorded ordered units | `=SUM(ProductUnits)` | 228,195 |
| `B6` | Recorded assigned units | `=SUM(WaveUnits)` | 215,192 |
| `B7` | Picking waves | `=COUNTA(WaveIds)` | 9,707 |
| `B8` | Product references with order records | `=COUNTA(ProductRefs)` | 208 |
| `B9` | Operator labels with assignment records | `=COUNTA(OperatorLabels)` | 22 |
| `B10` | Recorded location codes | `=COUNTA(LocationCodes)` | 1,221 |
| `B12` | Shared waves | `=SQL_Wave_Check!A2` | 9,707 |
| `B13` | Equal-quantity shared waves | `=SQL_Wave_Check!B2` | 7,394 |
| `B14` | Unequal-quantity shared waves | `=SQL_Wave_Check!C2` | 2,313 |
| `B15` | Wave quantity reconciliation rate | `=IF(B12=0,"",B13/B12)` | 76.17% |
| `B16` | Order-only waves | `=SQL_Wave_Check!E2` | 77 |
| `B17` | Picking-only waves | `=SQL_Wave_Check!F2` | 0 |
| `B19` | Location codes absent from master | `=COUNTIF(LocationStatus,"unmatched")` | 22 |
| `B20` | Assigned units at unmatched codes | `=SUMIF(LocationStatus,"unmatched",LocationUnits)` | 23,609 |
| `B21` | Assigned units at matched codes | `=B6-B20` | 191,583 |
| `B22` | Assigned units with a master-code match | `=IF(B6=0,"",B21/B6)` | 89.03% |

`B22` is a unit-weighted coverage ratio, not the percentage of physical warehouse locations used. A code match does not validate geometry. Display a blank rate as unavailable, with an adjacent explanation when the denominator is zero; keep it blank numerically rather than writing a text `N/A` into a numeric export field.

Use `F4:G4` for Measure / Value, and these descriptive wave measures:

| Cell | Measure | Formula | Current value |
| --- | --- | --- | ---: |
| `G5` | Median assigned units per wave | `=MEDIAN(WaveUnits)` | 24 |
| `G6` | Median product references per wave | `=MEDIAN(WaveProducts)` | 6 |
| `G7` | Median location codes per wave | `=MEDIAN(WaveLocations)` | 11 |
| `G9` | Minimum assigned units per wave | `=MIN(WaveUnits)` | 1 |
| `G10` | Maximum assigned units per wave | `=MAX(WaveUnits)` | 30 |

These are separate descriptive measures; do not combine them into an invented effort or performance score.

### Ranked source-linked tables

Use these blocks, preserving the existing SQL sort order rather than creating a new ranking rule. Each block has ten data rows. If a later input has fewer rows, return blanks beyond its end.

**Products:** headers `A25:D25`: Reference / Ordered units / Orders containing reference / Share of ordered units. Enter the following in row 26 and fill down through row 35:

```gs
A26 =IF(ROWS($A$26:A26)>COUNTA(ProductRefs),"",INDEX(ProductRefs,ROWS($A$26:A26)))
B26 =IF($A26="","",INDEX(ProductUnits,ROWS($A$26:A26)))
C26 =IF($A26="","",INDEX(ProductOrders,ROWS($A$26:A26)))
D26 =IF(OR($A26="",$B$5=0),"",B26/$B$5)
```

**Operator labels:** headers `A38:D38`: Operator label / Assigned units / Waves involving label / Share of assigned units. Enter in row 39 and fill down through row 48:

```gs
A39 =IF(ROWS($A$39:A39)>COUNTA(OperatorLabels),"",INDEX(OperatorLabels,ROWS($A$39:A39)))
B39 =IF($A39="","",INDEX(OperatorUnits,ROWS($A$39:A39)))
C39 =IF($A39="","",INDEX(OperatorWaves,ROWS($A$39:A39)))
D39 =IF(OR($A39="",$B$6=0),"",B39/$B$6)
```

**Recorded locations:** headers `A51:E51`: Location code / Assigned units / Waves involving code / Share of assigned units / Master status. Enter in row 52 and fill down through row 61:

```gs
A52 =IF(ROWS($A$52:A52)>COUNTA(LocationCodes),"",INDEX(LocationCodes,ROWS($A$52:A52)))
B52 =IF($A52="","",INDEX(LocationUnits,ROWS($A$52:A52)))
C52 =IF($A52="","",INDEX(LocationWaves,ROWS($A$52:A52)))
D52 =IF(OR($A52="",$B$6=0),"",B52/$B$6)
E52 =IF($A52="","",INDEX(LocationStatus,ROWS($A$52:A52)))
```

The `cell =formula` notation above identifies the target cell; enter only the right-hand formula in that cell. `ROWS` provides the rank position as formulas fill down. Absolute denominator references remain fixed. Do not sum order counts across products or wave counts across operator/location groups.

Current first rows should be product `8N10W9`: 18,070 units, 3,417 orders, 7.92%; label `Operator_1`: 26,405 units, 1,183 waves, 12.27%; location `RC-01`: 22,979 units, 2,283 waves, 10.68%, unmatched. These are verification examples, not hardcoded scorecard values.

## 7. Two native pivot review views

Create real Google Sheets pivots after native conversion if the authoring/import route does not preserve them. Static pasted pivot-looking summaries do not satisfy this requirement. Pivot sources include headers. Calculation ranges above exclude headers. Neither pivot feeds scorecard metrics; their totals provide an independent spreadsheet reconciliation view on `Checks`.

**Location-master coverage**, anchor `Pivots!A4`:

- Source: `SQL_Locations!A1:E1222`, resized from the new manifest at refresh.
- Row field: `location_status`, ascending.
- Values: SUM of `assigned_units`; COUNTA of `location_code` (text codes must be counted, not summed).
- Headers in `A4:C4`: status, assigned units, location-code count.
- Turn row totals off; no column grouping, filters, or calculated fields.
- Current data occupies `A5:C6`: matched / 191,583 / 1,199; unmatched / 23,609 / 22.
- With only one status present, use one data row and leave the other slot blank. The domain has at most two statuses. Audit sums over `B5:B6` and `C5:C6` remain valid without a grand-total row.

**Assigned units per wave**, anchor `Pivots!E4`:

- Source: `SQL_Waves!A1:D9708`, resized on refresh.
- Row field: `assigned_units`, ascending numeric order, no custom bins.
- Value: COUNTA of `wave_number`.
- Headers in `E4:F4`: assigned units per wave, wave count.
- Turn row totals off; no filters or calculated fields.
- Current result occupies `E5:F34`: 30 sizes, 1 through 30. Counts total 9,707. Size 24 has 5,920 waves.
- Refresh `WaveSizeValues` and `WaveSizeCounts` to the actual native pivot extent. Their row count must equal `COUNTUNIQUE(WaveUnits)`; their counts must sum to all picking waves. Do not assume the new maximum or distinct-size count remains 30.

## 8. Audit checks and expected outcomes

`Checks!A4:E4`: Check / Actual / Expected / Status / Explanation. All comparisons use unrounded values. Integer/count/label comparisons are exact; fractional percentages use absolute tolerance `1E-10`. An expected coverage gap is WARN. A structural, type, arithmetic, or reconciliation failure is FAIL.

### Input shape checks: rows 5 through 19

For each source, use a three-row block beginning at the row shown below. The expected value in column C is the indicated `Start_Here` cell. Column D uses `=IF(B5=C5,"PASS","FAIL")`, filled down with relative row references.

| Source | First audit row | Key data range | Expected count cell |
| --- | ---: | --- | --- |
| `SQL_Wave_Check` | 5 | `SQL_Wave_Check!A2:A2` | `Start_Here!B9` |
| `SQL_Waves` | 8 | `WaveIds` | `Start_Here!B10` |
| `SQL_Products` | 11 | `ProductRefs` | `Start_Here!B11` |
| `SQL_Operators` | 14 | `OperatorLabels` | `Start_Here!B12` |
| `SQL_Locations` | 17 | `LocationCodes` | `Start_Here!B13` |

Within each block, column B contains:

1. `=COUNTA(key_data_range)` to count imported records.
2. `=ROWS(key_data_range)` to check named-range length, not merely populated cells.
3. `=ROWS(SourceTab!A:A)-1` to check physical source grid rows against header plus manifest count. This metadata-sized full-column reference does not perform a data aggregation.

The raw summary key range uses its first count column for this shape check; zero is a populated value. Source tabs contain actual inputs, so their keys must not be replaced with formulas returning empty strings: COUNTA counts those strings as values. Native type/header checks in section 10 are also required.

### Numeric, coverage, percentage, and pivot checks

| Audit row | Check | Column B formula | Column C formula/value |
| ---: | --- | --- | --- |
| 21 | Ordered units | `=SUM(ProductUnits)` | `=Start_Here!B24` |
| 22 | Assigned units from waves | `=SUM(WaveUnits)` | `=Start_Here!B25` |
| 23 | Assigned units from operators | `=SUM(OperatorUnits)` | `=Scorecard!B6` |
| 24 | Assigned units from locations | `=SUM(LocationUnits)` | `=Scorecard!B6` |
| 25 | Shared-wave partition | `=SQL_Wave_Check!B2+SQL_Wave_Check!C2` | `=SQL_Wave_Check!A2` |
| 26 | Order-wave coverage | `=SQL_Wave_Check!A2+SQL_Wave_Check!E2` | `=Start_Here!B33` |
| 27 | Picking-wave coverage | `=SQL_Wave_Check!A2+SQL_Wave_Check!F2` | `=Start_Here!B34` |
| 28 | Shared-wave count | `=SQL_Wave_Check!A2` | `=Start_Here!B27` |
| 29 | Unmatched location codes | `=COUNTIF(LocationStatus,"unmatched")` | `=Start_Here!B30` |
| 30 | Unmatched assigned units | `=SUMIF(LocationStatus,"unmatched",LocationUnits)` | `=Start_Here!B26` |
| 31 | Recomputed agreement fraction | `=Scorecard!B15` | `=IF(ISBLANK(SQL_Wave_Check!D2),"",SQL_Wave_Check!D2/100)` |
| 32 | Product percentage control | `=IF(SUM(ProductUnits)=0,COUNTA(ProductSqlPct),SUM(ProductSqlPct)/100)` | `=IF(SUM(ProductUnits)=0,0,1)` |
| 33 | Operator percentage control | `=IF(SUM(OperatorUnits)=0,COUNTA(OperatorSqlPct),SUM(OperatorSqlPct)/100)` | `=IF(SUM(OperatorUnits)=0,0,1)` |
| 34 | Location percentage control | `=IF(SUM(LocationUnits)=0,COUNTA(LocationSqlPct),SUM(LocationSqlPct)/100)` | `=IF(SUM(LocationUnits)=0,0,1)` |
| 35 | Pivot location units | `=SUM(Pivots!B5:B6)` | `=Scorecard!B6` |
| 36 | Pivot location codes | `=SUM(Pivots!C5:C6)` | `=Scorecard!B10` |
| 37 | Pivot unmatched units | `=SUMIF(Pivots!A5:A6,"unmatched",Pivots!B5:B6)` | `=Scorecard!B20` |
| 38 | Pivot wave count | `=SUM(WaveSizeCounts)` | `=Scorecard!B7` |
| 39 | Pivot weighted units | `=SUMPRODUCT(WaveSizeValues,WaveSizeCounts)` | `=Scorecard!B6` |
| 40 | Pivot distinct-size range | `=ROWS(WaveSizeValues)` | `=COUNTUNIQUE(WaveUnits)` |
| 41 | Pivot count range length | `=ROWS(WaveSizeCounts)` | `=ROWS(WaveSizeValues)` |
| 42 | Imported integrity result | `=Start_Here!B31` | Text `ok` |

Rows 21:30 and 35:42 use exact equality status formulas. Rows 32:34 use `=IF(ABS(B32-C32)<=1E-10,"PASS","FAIL")`, filled down. All-zero source demand requires genuinely blank SQL shares: COUNTA must be zero, so accidental numeric zero-filling fails this control.

For row 31, branch on missing values before comparing numbers:

```gs
D31 =IF(AND(B31="",C31=""),"PASS",IF(OR(B31="",C31=""),"FAIL",IF(ABS(B31-C31)<=1E-10,"PASS","FAIL")))
```

`ISBLANK` checks the imported SQL NULL cell. The scorecard's `IF(...,"")` produces a formula result, so its missing result is tested with `=""`, not ISBLANK. This difference must be verified in native Sheets during Task 23.

Rows 44:47 are numeric unit-type checks. In column B enter `=COUNT(UnitRange)` using WaveUnits, ProductUnits, OperatorUnits, LocationUnits respectively. Column C uses `=ROWS(UnitRange)`. All must pass; numeric-looking text is not an acceptable substitute for numeric inputs. Read back all other numeric/count fields as numeric values during implementation.

Rows 49:52 are identifier-type checks: column B uses `=COUNT(IdRange)` for WaveIds, ProductRefs, OperatorLabels, LocationCodes respectively; column C is zero. These are useful sentinels, not complete text-fidelity tests. Native readback must also confirm text values and exact case/leading zeros.

Coverage warnings are separate from numeric agreement:

| Audit row | Actual in column B | Expected in C | Status in D |
| ---: | --- | ---: | --- |
| 54 | `=SQL_Wave_Check!E2` | 0 | `=IF(B54=0,"PASS","WARN")` |
| 55 | `=SQL_Wave_Check!F2` | 0 | `=IF(B55=0,"PASS","WARN")` |
| 56 | `=Scorecard!B19` | 0 | `=IF(B56=0,"PASS","WARN")` |
| 57 | `=Start_Here!B32` | Text `ok` | `=IF(B57="ok","PASS",IF(B57="warning","WARN","FAIL"))` |

Current structural/arithmetic checks should PASS. Expected WARN conditions are 77 order-only waves, 22 unmatched location codes, and manifest status warning. Zero picking-only waves PASS. Do not convert WARN to a hidden zero or an overall false claim of complete coverage.

Audit limitations: the five CSVs contain SQL summaries, not order/pick detail for every wave. Sheets can independently recompute the rate from imported equal/shared counts, totals, coverage ratios, and source-linked shares; it cannot independently reconstruct the 7,394 equal-wave classifications from these files alone. That calculation remains traceable to the tested SQL and database. A detailed wave-pair export would be a separately approved extension. Shape and arithmetic checks also cannot prove that every imported value is untouched; pre-import hashes and native sample/readback checks remain required.

## 9. Formatting and usability

Use a restrained native Google Sheets appearance: white background, black text, light gray headers, and subtle borders. No dark title bands, decorative dashboard cards, or heavy themes. Use consistent body text around 11 pt and a clear title; adjust widths and row heights until titles, definitions, numbers, and hashes are readable at normal zoom.

- `Scorecard` opens first. Keep headline rows and the location-coverage context visible near the top. Use integer format `#,##0` for counts and totals, `0.0` for median cells `G5:G7` so half-unit medians remain visible, and `0.00%` only in the specified output percentage cells/columns.
- Freeze row 1 and add filter views to the five tabular SQL inputs. Preserve source order. Do not add slicers that imply full-snapshot KPIs change with a selection.
- No merged cells in source, calculation, or pivot ranges. Keep pivot areas clear for native expansion.
- Protect formula/input areas against accidental overwrites; distinguish metadata inputs by labels rather than color alone.
- Use red for FAIL and amber for WARN/unmatched status. PASS may remain neutral. Do not color operator labels as good/bad performance or invent workload targets.
- Keep every pivot and audit tab visible. Version 1 uses ranked tables and pivots; an interactive Tableau dashboard remains a later task.

## 10. Task 23 creation and acceptance checklist

Task 22 does not establish connected Google Drive access. Before Task 23 authoring, verify available tools and the user's target. Follow the current Google Sheets skill's supported creation/import route, then verify the final native Sheet; do not claim completion from a local import file or static preview alone. Do not change sharing or publish publicly without authorization.

1. Verify all CSV hashes, manifest version, headers, row counts, exact per-table key uniqueness, text values, numeric parsing, percentage scales, and allowed match statuses before authoring. Reject mixed snapshots or relationship errors. Preserve known warnings.
2. Create the nine tabs, exact source grids, metadata, and named ranges. Any import artifact must preserve identifier strings and genuinely empty input cells. Build and inspect formulas before rollout. Create real native pivots after import if needed.
3. Read back every source header and row count, the full scorecard/check ranges, all pivot results, all named-range endpoints, and representative first/middle/last input rows. Verify all input fields' types through bounded native reads. In ranked tables, read first and last formula rows to verify relative and absolute references.
4. Reconcile the expected baseline: 228,195 ordered units; 215,192 assigned units; 9,707 picking waves; 7,394 equal of 9,707 shared waves; 76.17% displayed agreement; 22 unmatched codes holding 23,609 units; 191,583 matched units; 89.03% unit-weighted master-code coverage. Check the three first-ranked examples from section 6.
5. Confirm native pivot objects exist and recalculate, not just displayed cells. Wave-size frequency must total 9,707 and its weighted units must total 215,192. Location pivot counts must total 1,221 and units 215,192. Grand totals remain off to avoid double counting audit ranges.
6. Test in a disposable local prototype or an authorized duplicate before final handoff: no shared waves (counts zero, rate blank), genuine zero agreement (numeric 0%, not blank), all-zero unit totals (shares and coverage blank), a mixed matched/unmatched fixture with quantities greater than 1, a shared wave across labels/locations, fewer than ten ranked records, and one new source row requiring all ranges/pivots to resize. Confirm stale ranges, numeric text, zero-filled missing percentages, and an actual reconciliation mismatch produce FAIL.
7. Inspect the native workbook at normal zoom: no clipped numbers, broken references, formula errors, blocked pivot expansion, inconsistent source formatting, or hidden warnings. Any unresolved error blocks declaring Task 23 complete. Record the verified native URL and actual verification scope.

## 11. Refresh procedure and limits

This is a manual, complete-snapshot refresh, not a scheduled connection or automatic ingestion workflow.

1. Rebuild the database if source records changed, then export a fresh bundle into a new folder. Preserve raw files and prior exports.
2. Verify the new manifest and all five CSV hashes. Import all five inputs together; clear prior data fully rather than append or leave stale trailing rows.
3. Update Start_Here metadata/control values and import timestamp. Resize source grids, every named range, row-dependent formula fill, pivot source ranges, and the wave-pivot result ranges. Use the new manifest counts, not the baseline sizes in this document.
4. Preserve identifiers as text, numeric inputs as numbers, and missing rates as empty inputs. Keep source order and the full-snapshot inclusion rules. Recreate native pivots if the import path removes them.
5. Recalculate and reread the defined checks and representative inputs/outputs. Investigate any FAIL; keep changed coverage warnings visible. Do not claim the refreshed workbook is verified until the native acceptance checks pass.

No external benchmark, labor-hour denominator, completion flag, date filter, size mapping, extra storage scenario, or employee identity is added by this workbook. Its scope is the five existing analytical exports.

## Official formula and pivot references

These references ground the planned syntax/settings; they do not substitute for native verification:

- [Google Sheets function list](https://support.google.com/docs/table/25273?hl=en): function names and signatures used in the plan.
- [COUNTA](https://support.google.com/docs/answer/3093991?hl=en): includes zero-length text, which is why input blanks must remain genuinely empty.
- [COUNTUNIQUE](https://support.google.com/docs/answer/3093405?hl=en): distinct numeric wave-size counts for pivot range checks.
- [Create and use pivot tables](https://support.google.com/docs/answer/1272900?hl=en): headered sources and native pivot workflow.
- [Customize a pivot table](https://support.google.com/docs/answer/7572895?hl=en): grouping, sort order, and Show totals settings.

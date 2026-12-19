-- Analyst-authored Task 20 query: one row per code present in picking records.
-- Preserve repeated records, zero quantities, and codes missing from the master.
-- assigned_units sums recorded quantities, not visits or completed picks.
-- wave_count is distinct per code; these counts are nonadditive across locations.
-- Zero-quantity rows still establish location/wave presence.
-- assigned_unit_pct uses all assigned units, including unmatched codes, unrounded.
-- All-zero assignments give NULL percentages; empty picks give no location rows.
-- Aggregate before joining the unique locations.location_code key.
-- location_status reports code coverage, not coordinate or operational validation.
-- Unused master locations are outside this assignment-based output.
WITH location_totals AS (
    SELECT
        location_code,
        SUM(quantity) AS assigned_units,
        COUNT(DISTINCT wave_number) AS wave_count
    FROM picking_records
    GROUP BY location_code
)
SELECT
    t.location_code,
    t.assigned_units,
    t.wave_count,
    100.0 * t.assigned_units
        / NULLIF(
            (SELECT SUM(assigned_units) FROM location_totals),
            0
        ) AS assigned_unit_pct,
    CASE
        WHEN l.location_code IS NULL THEN 'unmatched'
        ELSE 'matched'
    END AS location_status
FROM location_totals AS t
LEFT JOIN locations AS l
    ON t.location_code = l.location_code
ORDER BY t.assigned_units DESC, t.location_code ASC;

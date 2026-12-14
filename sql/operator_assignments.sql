-- Analyst-authored Task 19 query: one row per label present in picking records.
-- assigned_units: sum recorded quantities, preserving repeats and zero quantities.
-- wave_count: distinct waves per label; shared waves make these counts nonadditive.
-- Zero-quantity records still establish label/wave presence.
-- assigned_share_pct: percent of all recorded assigned units; retain full precision.
-- All-zero demand gives NULL shares; empty input gives no label rows.
-- Retain assignments at unmatched locations; no master-table join or size filter.
-- Labels do not establish employee identity, complete workload, hours, or completion.
-- These measures do not establish productivity, staffing fairness, or efficiency.
WITH operator_totals AS (
    SELECT
        operator_label,
        SUM(quantity) AS assigned_units,
        COUNT(DISTINCT wave_number) AS wave_count
    FROM picking_records
    GROUP BY operator_label
)
SELECT
    operator_label,
    assigned_units,
    wave_count,
    100.0 * assigned_units
        / NULLIF(
            (SELECT SUM(assigned_units) FROM operator_totals),
            0
        ) AS assigned_share_pct
FROM operator_totals
ORDER BY assigned_units DESC, operator_label ASC;

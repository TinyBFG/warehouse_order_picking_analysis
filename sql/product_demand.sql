-- Analyst-authored Task 18 query: one row per reference present in order records.
-- Preserve repeated records, all raw sizes, and zero-quantity rows in this snapshot.
-- ordered_units: recorded quantities, not completed picks or confirmed fulfillment.
-- order_count: distinct orders with records for this reference, including zero units.
-- Per-product order counts are not additive across products in the same order.
-- demand_share_pct: percent of all recorded order units; no rounding in calculation.
-- All-zero demand gives NULL shares; empty input gives no product rows.
WITH product_totals AS (
    SELECT
        reference,
        SUM(quantity) AS ordered_units,
        COUNT(DISTINCT order_number) AS order_count
    FROM order_records
    GROUP BY reference
)
SELECT
    reference,
    ordered_units,
    order_count,
    100.0 * ordered_units
        / NULLIF(
            (SELECT SUM(ordered_units) FROM product_totals),
            0
        ) AS demand_share_pct
FROM product_totals
ORDER BY ordered_units DESC, reference ASC;

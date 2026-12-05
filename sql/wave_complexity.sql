-- Analyst-authored Task 17 query: one row per recorded picking wave.
-- assigned_units: sum quantity, retaining repeated records and zero quantities.
-- distinct_products: distinct references, not product/size variants.
-- distinct_locations: distinct recorded codes, including codes absent from the master.
-- Zero-quantity records still contribute their product/location to recorded variety.
-- These are separate descriptive measures; no combined complexity score is implied.
-- Counts do not establish duration, travel distance, completed work, or worker efficiency.
-- Distinct counts are per wave and are not additive warehouse-wide unique counts.
SELECT
    wave_number,
    SUM(quantity) AS assigned_units,
    COUNT(DISTINCT reference) AS distinct_products,
    COUNT(DISTINCT location_code) AS distinct_locations
FROM picking_records
GROUP BY wave_number
ORDER BY
    assigned_units DESC,
    wave_number ASC;

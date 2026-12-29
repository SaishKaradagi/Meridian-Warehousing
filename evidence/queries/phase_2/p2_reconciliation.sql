-- Proves: no row is lost. Every Bronze row is in Silver or in quarantine
-- Expect: difference = 0 on every line, and 5000 Silver rows per inventory batch
WITH bronze AS (
  SELECT 'inventory_snapshots' AS entity, _batch_number, count(*) AS bronze_rows FROM meridian_t08_dev.bronze.inventory GROUP BY ALL
  UNION ALL
  SELECT 'sales_lines', _batch_number, count(*) FROM meridian_t08_dev.bronze.catalog_sales GROUP BY ALL
),
silver AS (
  SELECT 'inventory_snapshots' AS entity, _batch_number, count(*) AS silver_rows FROM meridian_t08_dev.silver.inventory_snapshots GROUP BY ALL
  UNION ALL
  SELECT 'sales_lines', _batch_number, count(*) FROM meridian_t08_dev.silver.sales_lines GROUP BY ALL
),
rejected AS (
  SELECT entity, _batch_number, count(*) AS quarantined_rows FROM meridian_t08_dev.ops.quarantine GROUP BY ALL
)
SELECT entity, _batch_number, bronze_rows, silver_rows, quarantined_rows,
       bronze_rows - silver_rows - quarantined_rows AS difference
FROM bronze
JOIN silver USING (entity, _batch_number)
LEFT JOIN rejected USING (entity, _batch_number)
ORDER BY entity, _batch_number;

-- Proves: one row per business key in Silver, and one current version per item
-- Expect: 0 on every line
SELECT 'inventory_snapshots' AS silver_table, count(*) - count(DISTINCT date_key, warehouse_key, item_key) AS duplicate_keys FROM meridian_t08_dev.silver.inventory_snapshots
UNION ALL
SELECT 'sales_lines', count(*) - count(DISTINCT order_number, item_key) FROM meridian_t08_dev.silver.sales_lines
UNION ALL
SELECT 'items (current)', count(*) - count(DISTINCT item_key) FROM meridian_t08_dev.silver.items WHERE __END_AT IS NULL
UNION ALL
SELECT 'warehouses', count(*) - count(DISTINCT warehouse_key) FROM meridian_t08_dev.silver.warehouses
UNION ALL
SELECT 'calendar', count(*) - count(DISTINCT date_key) FROM meridian_t08_dev.silver.calendar;

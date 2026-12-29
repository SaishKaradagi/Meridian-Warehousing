-- Phase 4 checks beyond the evidence queries. Dev catalog shown.

-- 1. Protected columns and tables, read from the catalog: expect 2 masks and 4 row filters
SELECT 'mask' AS control, concat_ws('.', table_schema, table_name, column_name) AS object, mask_name AS function_name
FROM meridian_t08_dev.information_schema.column_masks
UNION ALL
SELECT 'row filter', concat_ws('.', table_schema, table_name), filter_name
FROM meridian_t08_dev.information_schema.row_filters
ORDER BY control, object;

-- 2. Consumers can read Gold objects only: expect one row, gold, 7 objects
SELECT table_schema, count(*) AS objects FROM meridian_t08_dev.information_schema.table_privileges
WHERE grantee = 'account users' AND privilege_type = 'SELECT' AND table_schema <> 'information_schema'
GROUP BY table_schema;

-- 3. No access to a whole schema or catalog: expect USE_SCHEMA on gold only
SELECT schema_name, privilege_type FROM meridian_t08_dev.information_schema.schema_privileges
WHERE grantee = 'account users' AND schema_name <> 'information_schema';

-- 4. Gold columns named like money that nobody classified: expect no rows (current_price is public on purpose)
SELECT c.table_name, c.column_name FROM meridian_t08_dev.information_schema.columns c
JOIN meridian_t08_dev.information_schema.tables t USING (table_schema, table_name)
LEFT ANTI JOIN meridian_t08_dev.information_schema.column_tags g
  ON g.schema_name = c.table_schema AND g.table_name = c.table_name AND g.column_name = c.column_name
WHERE c.table_schema = 'gold' AND c.column_name RLIKE 'cost|value' AND t.table_type <> 'METRIC_VIEW'
  AND c.table_name NOT LIKE '\\_\\_materialization%';

-- 5. The metric view follows the filter and the masks of its fact: expect 0 different rows for every reader
SELECT count_if(NOT (m.units <=> f.units AND m.value <=> f.value)) AS different
FROM (SELECT warehouse_state AS state, MEASURE(units_on_hand) AS units, MEASURE(stock_value) AS value
      FROM meridian_t08_dev.gold.mv_inventory_kpis GROUP BY ALL) m
FULL JOIN (SELECT warehouse_state AS state, sum(units_on_hand) AS units, sum(stock_value) AS value
           FROM meridian_t08_dev.gold.fct_inventory_snapshot
           WHERE snapshot_date = (SELECT max(snapshot_date) FROM meridian_t08_dev.silver.inventory_snapshots) GROUP BY ALL) f USING (state);

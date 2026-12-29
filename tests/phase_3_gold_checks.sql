-- Phase 3 checks beyond the evidence queries. Dev catalog shown.

-- 1. Gold keeps every Silver row and unit: expect 0, 0, 0, 0
SELECT (SELECT count(*) FROM meridian_t08_dev.gold.fct_inventory_snapshot) - (SELECT count(*) FROM meridian_t08_dev.silver.inventory_snapshots) AS stock_rows,
       (SELECT sum(units_on_hand) FROM meridian_t08_dev.gold.fct_inventory_snapshot) - (SELECT sum(quantity_on_hand) FROM meridian_t08_dev.silver.inventory_snapshots) AS stock_units,
       (SELECT sum(order_lines) FROM meridian_t08_dev.gold.fct_weekly_demand) - (SELECT count(*) FROM meridian_t08_dev.silver.sales_lines) AS demand_lines,
       (SELECT sum(demand_units) FROM meridian_t08_dev.gold.fct_weekly_demand) - (SELECT sum(quantity_sold) FROM meridian_t08_dev.silver.sales_lines) AS demand_units;

-- 2. One row per declared key: expect 0 on every line
SELECT 'dim_warehouse' AS gold_table, count(*) - count(DISTINCT warehouse_key) AS duplicate_keys FROM meridian_t08_dev.gold.dim_warehouse
UNION ALL SELECT 'dim_date', count(*) - count(DISTINCT calendar_date) FROM meridian_t08_dev.gold.dim_date
UNION ALL SELECT 'dim_item', count(*) - count(DISTINCT item_version_key) FROM meridian_t08_dev.gold.dim_item
UNION ALL SELECT 'fct_weekly_demand', count(*) - count(DISTINCT snapshot_date, warehouse_key, item_key) FROM meridian_t08_dev.gold.fct_weekly_demand
UNION ALL SELECT 'fct_inventory_snapshot', count(*) - count(DISTINCT snapshot_date, warehouse_key, item_key) FROM meridian_t08_dev.gold.fct_inventory_snapshot;

-- 3. No fact row without its dimension row, and no demand without a stock row: expect 0, 0, 0, 0
SELECT count_if(w.warehouse_key IS NULL) AS no_warehouse, count_if(i.item_version_key IS NULL) AS no_item, count_if(d.calendar_date IS NULL) AS no_date,
       (SELECT count(*) FROM meridian_t08_dev.gold.fct_weekly_demand x LEFT ANTI JOIN meridian_t08_dev.gold.fct_inventory_snapshot y
          ON x.snapshot_date = y.snapshot_date AND x.warehouse_key = y.warehouse_key AND x.item_key = y.item_key) AS demand_without_stock
FROM meridian_t08_dev.gold.fct_inventory_snapshot f
LEFT JOIN meridian_t08_dev.gold.dim_warehouse w ON f.warehouse_key = w.warehouse_key
LEFT JOIN meridian_t08_dev.gold.dim_item i ON f.item_version_key = i.item_version_key
LEFT JOIN meridian_t08_dev.gold.dim_date d ON f.snapshot_date = d.calendar_date;

-- 4. Every KPI by state and month, metric view against plain SQL: expect 0 different rows
WITH bounds AS (
  SELECT DISTINCT trunc(snapshot_date, 'month') AS month, snapshot_date FROM meridian_t08_dev.gold.fct_inventory_snapshot
),
stock AS (
  SELECT trunc(snapshot_date, 'month') AS month, warehouse_state AS state, sum(units_on_hand) AS units, sum(stock_value) AS value,
         count_if(is_stock_out) / count(units_on_hand) AS stock_out, count_if(is_slow_mover) / nullif(count(is_slow_mover), 0) AS slow
  FROM meridian_t08_dev.gold.fct_inventory_snapshot WHERE is_month_close GROUP BY ALL
),
demand AS (
  SELECT trunc(snapshot_date, 'month') AS month, warehouse_state AS state, sum(demand_units) AS units FROM meridian_t08_dev.gold.fct_weekly_demand GROUP BY ALL
),
weeks AS (SELECT month, count(*) AS weeks FROM bounds GROUP BY month),
by_hand AS (
  SELECT s.*, d.units / w.weeks AS weekly, s.units / (d.units / w.weeks) AS cover
  FROM stock s JOIN demand d USING (month, state) JOIN weeks w USING (month)
),
metric AS (
  SELECT to_date(snapshot_month) AS month, warehouse_state AS state, MEASURE(units_on_hand) AS units, MEASURE(stock_value) AS value, MEASURE(stock_out_rate) AS stock_out,
         MEASURE(slow_mover_share) AS slow, MEASURE(average_weekly_demand) AS weekly, MEASURE(weeks_of_cover) AS cover
  FROM meridian_t08_dev.gold.mv_inventory_kpis GROUP BY ALL
)
SELECT count(*) AS compared,
       count_if(NOT (h.units <=> m.units AND h.value <=> m.value AND round(h.stock_out, 8) <=> round(m.stock_out, 8) AND round(h.slow, 8) <=> round(m.slow, 8)
                     AND round(h.weekly, 6) <=> round(m.weekly, 6) AND round(h.cover, 6) <=> round(m.cover, 6))) AS different
FROM by_hand h FULL JOIN metric m USING (month, state);

-- 5. Slow-mover flag recalculated from Silver for the last snapshot: expect 0 different
WITH last_day AS (SELECT max(snapshot_date) AS d, count(DISTINCT snapshot_date) AS weeks FROM meridian_t08_dev.silver.inventory_snapshots),
sold AS (SELECT warehouse_key, item_key, sum(quantity_sold) AS units FROM meridian_t08_dev.silver.sales_lines GROUP BY ALL)
SELECT count(*) AS judged, count_if(f.is_slow_mover <> (f.units_on_hand > 52 * coalesce(s.units, 0) / l.weeks)) AS different
FROM meridian_t08_dev.gold.fct_inventory_snapshot f JOIN last_day l ON f.snapshot_date = l.d
LEFT JOIN sold s ON s.warehouse_key = f.warehouse_key AND s.item_key = f.item_key
WHERE f.is_slow_mover IS NOT NULL;

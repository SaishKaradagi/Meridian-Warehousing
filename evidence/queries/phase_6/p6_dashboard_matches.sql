-- Proves: the dashboard counters equal hand-written SQL on the star schema
-- Expect: one row per KPI, both columns equal. Compare them with the counters when no filter is set
WITH stock AS (
  SELECT sum(units_on_hand)                                         AS units,
         count_if(is_stock_out) / count(is_stock_out)               AS stock_out_rate,
         count_if(is_slow_mover) / count(is_slow_mover)             AS slow_mover_share
  FROM meridian_t08_dev.gold.fct_inventory_snapshot
  WHERE snapshot_date = (SELECT max(snapshot_date) FROM meridian_t08_dev.gold.fct_inventory_snapshot)
),
demand AS (
  SELECT sum(demand_units) / (SELECT count(DISTINCT snapshot_date) FROM meridian_t08_dev.gold.fct_inventory_snapshot) AS weekly_demand
  FROM meridian_t08_dev.gold.fct_weekly_demand
),
metric_view AS (
  SELECT MEASURE(units_on_hand) AS units, MEASURE(stock_out_rate) AS stock_out_rate, MEASURE(slow_mover_share) AS slow_mover_share,
         MEASURE(average_weekly_demand) AS weekly_demand, MEASURE(weeks_of_cover) AS weeks_of_cover
  FROM meridian_t08_dev.gold.mv_inventory_kpis
)
SELECT kpi, round(dashboard, 2) AS dashboard, round(hand_written, 2) AS hand_written, abs(dashboard - hand_written) < 0.000001 AS is_equal
FROM metric_view AS m CROSS JOIN stock AS s CROSS JOIN demand AS d
LATERAL VIEW stack(5,
  'Units on hand',         double(m.units),                  double(s.units),
  'Stock-out rate (%)',    double(100 * m.stock_out_rate),   double(100 * s.stock_out_rate),
  'Weeks of cover',        double(m.weeks_of_cover),         double(s.units / d.weekly_demand),
  'Slow-mover share (%)',  double(100 * m.slow_mover_share), double(100 * s.slow_mover_share),
  'Average weekly demand', double(m.weekly_demand),          double(d.weekly_demand)
) AS kpi, dashboard, hand_written;

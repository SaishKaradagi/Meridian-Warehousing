-- Proves: the metric view returns the closing balance, not the sum of all weeks
-- Expect: difference = 0 on every line, and a much larger wrong_sum_of_weeks
WITH metric AS (
  SELECT warehouse_state, MEASURE(units_on_hand) AS metric_view_units
  FROM meridian_t08_dev.gold.mv_inventory_kpis
  GROUP BY warehouse_state
),
by_hand AS (
  SELECT warehouse_state,
         sum(units_on_hand) FILTER (WHERE snapshot_date = (SELECT max(snapshot_date) FROM meridian_t08_dev.gold.fct_inventory_snapshot)) AS fact_table_units,
         sum(units_on_hand) AS wrong_sum_of_weeks
  FROM meridian_t08_dev.gold.fct_inventory_snapshot
  GROUP BY warehouse_state
)
SELECT warehouse_state, metric_view_units, fact_table_units,
       metric_view_units - fact_table_units AS difference,
       wrong_sum_of_weeks
FROM metric JOIN by_hand USING (warehouse_state)
ORDER BY warehouse_state;

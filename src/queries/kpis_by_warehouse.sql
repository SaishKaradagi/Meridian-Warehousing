-- Which warehouses hold the stock, and how long will it last?
-- Reads the metric view. Stock is the closing balance of the period, demand is the weekly average of the period
SELECT warehouse_state,
       warehouse_name,
       MEASURE(units_on_hand)         AS units_on_hand,
       MEASURE(stock_value)           AS stock_value,
       MEASURE(stock_out_rate)        AS stock_out_rate,
       MEASURE(average_weekly_demand) AS average_weekly_demand,
       MEASURE(weeks_of_cover)        AS weeks_of_cover,
       MEASURE(slow_mover_share)      AS slow_mover_share
FROM mv_inventory_kpis
WHERE snapshot_date BETWEEN :from_date AND :to_date
  AND (:warehouse_state = 'ALL' OR warehouse_state = :warehouse_state)
GROUP BY warehouse_state, warehouse_name
HAVING MEASURE(units_on_hand) >= :minimum_units
ORDER BY warehouse_state, warehouse_name;

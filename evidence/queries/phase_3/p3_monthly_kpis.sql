-- Proves: all KPIs come from one definition, by month
-- Expect: three months, October to December 2002
SELECT snapshot_month,
       MEASURE(units_on_hand)                    AS units_on_hand,
       round(MEASURE(stock_value))               AS stock_value,
       round(100 * MEASURE(stock_out_rate), 2)   AS stock_out_pct,
       round(MEASURE(average_weekly_demand))     AS weekly_demand,
       round(MEASURE(weeks_of_cover), 1)         AS weeks_of_cover,
       round(100 * MEASURE(slow_mover_share), 1) AS slow_mover_pct
FROM meridian_t08_dev.gold.mv_inventory_kpis
GROUP BY snapshot_month
ORDER BY snapshot_month;

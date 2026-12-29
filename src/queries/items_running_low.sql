-- Which items should be reordered first?
-- Uses the last stock count on or before the chosen date and the recent weekly demand
SELECT stock.snapshot_date,
       warehouse.state          AS warehouse_state,
       warehouse.warehouse_name,
       item.category,
       item.product_name,
       stock.units_on_hand,
       round(stock.recent_weekly_demand, 1) AS recent_weekly_demand,
       round(try_divide(stock.units_on_hand, stock.recent_weekly_demand), 1) AS weeks_of_cover
FROM fct_inventory_snapshot AS stock
JOIN dim_warehouse AS warehouse ON stock.warehouse_key = warehouse.warehouse_key
JOIN dim_item      AS item      ON stock.item_version_key = item.item_version_key
WHERE stock.snapshot_date = (SELECT max(snapshot_date) FROM fct_inventory_snapshot WHERE snapshot_date <= :as_of_date)
  AND (:category = 'ALL' OR item.category = :category)
  AND try_divide(stock.units_on_hand, stock.recent_weekly_demand) < :maximum_weeks_of_cover
ORDER BY weeks_of_cover, recent_weekly_demand DESC, product_name;

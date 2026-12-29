-- Which prices changed, and what was sold per week under each price?
-- Point-in-time join: every week counts towards the item version that was valid in that week
WITH versions AS (
  SELECT *,
         lag(current_price) OVER (PARTITION BY item_key ORDER BY valid_from) AS previous_price
  FROM dim_item
),
weekly AS (
  SELECT stock.item_version_key,
         count(DISTINCT stock.snapshot_date)   AS weeks_at_this_price,
         coalesce(sum(demand.demand_units), 0) AS units_sold
  FROM fct_inventory_snapshot AS stock
  LEFT JOIN fct_weekly_demand AS demand
    ON  stock.snapshot_date = demand.snapshot_date
    AND stock.warehouse_key = demand.warehouse_key
    AND stock.item_key = demand.item_key
  GROUP BY stock.item_version_key
)
SELECT versions.category,
       versions.product_name,
       versions.valid_from,
       versions.valid_to,
       versions.previous_price,
       versions.current_price AS new_price,
       round(100 * try_divide(versions.current_price - versions.previous_price, versions.previous_price), 1) AS change_percent,
       weekly.weeks_at_this_price,
       round(weekly.units_sold / weekly.weeks_at_this_price, 1) AS units_sold_per_week
FROM versions
JOIN weekly ON versions.item_version_key = weekly.item_version_key
WHERE versions.valid_from >= :changed_since
  AND (:category = 'ALL' OR versions.category = :category)
  AND abs(try_divide(versions.current_price - versions.previous_price, versions.previous_price)) * 100 >= :minimum_change_percent
ORDER BY change_percent DESC, versions.product_name, versions.valid_from;

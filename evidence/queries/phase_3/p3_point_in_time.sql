-- Proves: a fact meets the item version that was valid on its own date
-- Expect: item 1002 with price 4.45, then 4.90, then 4.65 from 2002-10-17 on
SELECT f.snapshot_date, f.item_key, i.current_price, i.valid_from, i.valid_to, f.item_version_key
FROM meridian_t08_dev.gold.fct_inventory_snapshot f
JOIN meridian_t08_dev.gold.dim_item i ON f.item_version_key = i.item_version_key
WHERE f.item_key = 1002 AND f.warehouse_key = 1
ORDER BY f.snapshot_date
LIMIT 5;

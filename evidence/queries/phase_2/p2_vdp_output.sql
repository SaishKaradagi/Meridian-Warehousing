-- Proves: the visual data prep wrote its answer to Gold
-- Expect: 4 rows, items at zero stock in the latest snapshot of each warehouse
SELECT *
FROM meridian_t08_dev.gold.vdp_zero_stock_items
ORDER BY warehouse_key, item_key;

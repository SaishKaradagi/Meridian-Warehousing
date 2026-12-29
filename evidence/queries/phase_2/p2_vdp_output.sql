-- Proves: the visual data prep wrote its answer to Gold
-- Expect: items at zero stock in the latest snapshot of each warehouse. 4 rows after batch 3, 7 after batch 13
SELECT *
FROM meridian_t08_dev.gold.vdp_zero_stock_items
ORDER BY warehouse_key, item_key;

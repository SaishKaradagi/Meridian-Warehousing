-- Proves: SCD Type 2 keeps every price with its valid dates
-- Expect: three versions per item, the last one with an empty __END_AT
SELECT item_key, current_price, __START_AT, __END_AT, __END_AT IS NULL AS is_current
FROM meridian_t08_dev.silver.items
WHERE item_key IN (1002, 10047)
ORDER BY item_key, __START_AT;

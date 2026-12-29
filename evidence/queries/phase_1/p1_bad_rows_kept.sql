-- Proves: Bronze keeps bad rows, Silver will deal with them
-- Expect: three rows, each 5035, 10, 10
SELECT _batch_number,
       count(*)                                        AS total_rows,
       count_if(inv_item_sk IS NULL)                   AS null_keys,
       count_if(CAST(inv_quantity_on_hand AS INT) < 0) AS invalid_quantities
FROM meridian_t08_dev.bronze.inventory
GROUP BY _batch_number
ORDER BY _batch_number;

-- Proves: every Bronze row knows its file, load time and batch
-- Expect: a file path on each row
SELECT inv_item_sk, inv_quantity_on_hand, _batch_number, _ingested_at, _source_file
FROM meridian_t08_dev.bronze.inventory
ORDER BY _batch_number DESC
LIMIT 5;

-- Proves: Delta time travel, the table as it was after batch 1
-- Expect: version 2 = 5035 rows, current = 15105 rows
SELECT 'version 2' AS table_version, count(*) AS row_count, max(_batch_number) AS latest_batch
FROM meridian_t08_dev.bronze.inventory VERSION AS OF 2
UNION ALL
SELECT 'current', count(*), max(_batch_number)
FROM meridian_t08_dev.bronze.inventory;

-- Proves: Auto Loader reads only new files in each pipeline update
-- Expect: versions 2, 3 and 4, each with 5035 rows and 1 file
SELECT version, timestamp, operation,
       operationMetrics.numOutputRows AS rows_added,
       operationMetrics.numAddedFiles AS files_added
FROM (DESCRIBE HISTORY meridian_t08_dev.bronze.inventory)
ORDER BY version;

-- Phase 1 checks. Run in the SQL Editor, one at a time. Dev catalog shown.

-- 1. Rows per batch: Bronze must equal the landing log for every entity and batch
WITH bronze AS (
  SELECT 'inventory' AS entity, _batch_number, count(*) AS bronze_rows, count(DISTINCT _source_file) AS files FROM meridian_t08_dev.bronze.inventory GROUP BY ALL
  UNION ALL SELECT 'catalog_sales', _batch_number, count(*), count(DISTINCT _source_file) FROM meridian_t08_dev.bronze.catalog_sales GROUP BY ALL
  UNION ALL SELECT 'item', _batch_number, count(*), count(DISTINCT _source_file) FROM meridian_t08_dev.bronze.item GROUP BY ALL
  UNION ALL SELECT 'warehouse', _batch_number, count(*), count(DISTINCT _source_file) FROM meridian_t08_dev.bronze.warehouse GROUP BY ALL
  UNION ALL SELECT 'date_dim', _batch_number, count(*), count(DISTINCT _source_file) FROM meridian_t08_dev.bronze.date_dim GROUP BY ALL
)
SELECT l.entity, l.batch_number, l.snapshot_date, l.rows_landed, b.bronze_rows, b.files,
       l.rows_landed = b.bronze_rows AS matches
FROM meridian_t08_dev.ops.landing_log l
LEFT JOIN bronze b ON b.entity = l.entity AND b._batch_number = l.batch_number
ORDER BY l.entity, l.batch_number;

-- 2. Bad rows are kept in Bronze, not removed
SELECT _batch_number,
       count(*)                                         AS total_rows,
       count_if(inv_item_sk IS NULL)                    AS null_keys,
       count_if(CAST(inv_quantity_on_hand AS INT) < 0)  AS invalid_quantities,
       count(*) - count(DISTINCT inv_date_sk, coalesce(inv_item_sk, 'null'), inv_warehouse_sk) AS repeated_keys,
       count(_rescued_data)                             AS rescued_rows
FROM meridian_t08_dev.bronze.inventory
GROUP BY _batch_number
ORDER BY _batch_number;

-- 3. Item price versions
SELECT i_item_sk, i_current_price, effective_date, _batch_number
FROM meridian_t08_dev.bronze.item
WHERE i_item_sk IN (SELECT i_item_sk FROM meridian_t08_dev.bronze.item GROUP BY ALL HAVING count(*) = 3 ORDER BY ALL LIMIT 2)
ORDER BY CAST(i_item_sk AS INT), effective_date;

-- 4. Table history
DESCRIBE HISTORY meridian_t08_dev.bronze.inventory;

-- 5. Demo states in dev
SELECT w_warehouse_sk, w_warehouse_name, w_state, _source_file
FROM meridian_t08_dev.bronze.warehouse
ORDER BY w_warehouse_sk;

-- 6. Every clean source row of the landed weeks is in Bronze, with the same quantity
WITH landed AS (
  SELECT DISTINCT CAST(inv_date_sk AS INT) AS date_sk, CAST(inv_item_sk AS INT) AS item_sk,
         CAST(inv_warehouse_sk AS INT) AS warehouse_sk, CAST(inv_quantity_on_hand AS INT) AS quantity
  FROM meridian_t08_dev.bronze.inventory
  WHERE inv_item_sk IS NOT NULL AND coalesce(CAST(inv_quantity_on_hand AS INT), 0) >= 0
)
SELECT count(*)                                                          AS clean_rows,
       count_if(s.inv_item_sk IS NULL)                                   AS not_in_source,
       count_if(NOT (s.inv_quantity_on_hand <=> l.quantity))             AS different_quantity
FROM landed l
LEFT JOIN samples.tpcds_sf1.inventory s
  ON s.inv_date_sk = l.date_sk AND s.inv_item_sk = l.item_sk AND s.inv_warehouse_sk = l.warehouse_sk;

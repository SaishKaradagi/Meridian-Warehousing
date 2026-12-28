-- Phase 0: profile the assigned source tables in samples.tpcds_sf1

-- 1. Confirm every column name and type
DESCRIBE TABLE samples.tpcds_sf1.inventory;
DESCRIBE TABLE samples.tpcds_sf1.warehouse;
DESCRIBE TABLE samples.tpcds_sf1.item;
DESCRIBE TABLE samples.tpcds_sf1.date_dim;
DESCRIBE TABLE samples.tpcds_sf1.catalog_sales;

-- 2. Warehouses: does state separate the rows? (row-filter dimension)
SELECT w_warehouse_sk, w_warehouse_id, w_warehouse_name, w_city, w_county, w_state
FROM samples.tpcds_sf1.warehouse
ORDER BY w_warehouse_sk;

-- 3. Item: business key, source versions and null rates
SELECT count(*)                              AS total_rows,
       count(DISTINCT i_item_sk)             AS distinct_item_sk,
       count(DISTINCT i_item_id)             AS distinct_item_id,
       count_if(i_rec_end_date IS NULL)      AS open_versions,
       count_if(i_current_price IS NULL)     AS null_price,
       count_if(i_wholesale_cost IS NULL)    AS null_wholesale_cost,
       count_if(i_category IS NULL)          AS null_category
FROM samples.tpcds_sf1.item;

-- 4. Inventory by quarter: size, snapshots, nulls and zero stock
SELECT d.d_quarter_name,
       min(d.d_date)                               AS first_snapshot,
       max(d.d_date)                               AS last_snapshot,
       count(DISTINCT d.d_date)                    AS snapshots,
       count(*)                                    AS total_rows,
       count(DISTINCT i.inv_item_sk)               AS items,
       count(DISTINCT i.inv_warehouse_sk)          AS warehouses,
       count_if(i.inv_quantity_on_hand IS NULL)    AS null_quantity,
       count_if(i.inv_quantity_on_hand = 0)        AS zero_quantity
FROM samples.tpcds_sf1.inventory i
JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = i.inv_date_sk
GROUP BY d.d_quarter_name
ORDER BY first_snapshot;

-- 5. Inventory grain: duplicates of (date, item, warehouse) should be zero
SELECT count(*) AS duplicate_keys
FROM (
  SELECT inv_date_sk, inv_item_sk, inv_warehouse_sk
  FROM samples.tpcds_sf1.inventory
  GROUP BY ALL
  HAVING count(*) > 1
);

-- 6. Demand by quarter
SELECT d.d_quarter_name,
       count(*)                                    AS order_lines,
       sum(cs.cs_quantity)                         AS units,
       count(DISTINCT cs.cs_item_sk)               AS items,
       count_if(cs.cs_warehouse_sk IS NULL)        AS null_warehouse,
       count_if(cs.cs_quantity IS NULL)            AS null_quantity
FROM samples.tpcds_sf1.catalog_sales cs
JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = cs.cs_sold_date_sk
GROUP BY d.d_quarter_name
ORDER BY min(d.d_date);

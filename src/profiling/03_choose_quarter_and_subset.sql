-- Phase 0: choose the quarter and the item subset

-- 1. Are the same items counted in every weekly snapshot of the quarter?
WITH weekly AS (
  SELECT d.d_quarter_name, i.inv_item_sk, count(DISTINCT i.inv_date_sk) AS weeks
  FROM samples.tpcds_sf1.inventory i
  JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = i.inv_date_sk
  WHERE d.d_qoy = 4
  GROUP BY ALL
)
SELECT d_quarter_name, weeks, count(*) AS items
FROM weekly
GROUP BY ALL
ORDER BY ALL;

-- 2. How many source versions does each item id have?
SELECT versions, count(*) AS item_ids
FROM (SELECT i_item_id, count(*) AS versions FROM samples.tpcds_sf1.item GROUP BY i_item_id)
GROUP BY versions
ORDER BY versions;

-- 3. Closing snapshot of a 1,000 item subset, picked by a repeatable hash of the item key
WITH q4 AS (
  SELECT d.d_quarter_name, d.d_date, i.inv_item_sk, i.inv_warehouse_sk, i.inv_quantity_on_hand AS qty
  FROM samples.tpcds_sf1.inventory i
  JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = i.inv_date_sk
  WHERE d.d_qoy = 4
),
ranked AS (
  SELECT *,
         dense_rank() OVER (PARTITION BY d_quarter_name ORDER BY xxhash64(inv_item_sk), inv_item_sk) AS item_rank,
         max(d_date) OVER (PARTITION BY d_quarter_name) AS last_date
  FROM q4
)
SELECT d_quarter_name,
       count(*)                                                                   AS subset_rows,
       count_if(d_date = last_date)                                               AS closing_rows,
       count_if(qty = 0)                                                          AS zero_all_weeks,
       count_if(qty = 0 AND d_date = last_date)                                   AS zero_at_close,
       count(DISTINCT CASE WHEN qty = 0 AND d_date = last_date THEN inv_warehouse_sk END) AS warehouses_with_zero,
       count_if(qty IS NULL)                                                      AS null_quantity
FROM ranked
WHERE item_rank <= 1000
GROUP BY d_quarter_name
ORDER BY d_quarter_name;

-- 4. Weekly demand per item and warehouse for all items in each fourth quarter
SELECT d.d_quarter_name,
       count(*)                                                          AS order_lines,
       count(DISTINCT cs.cs_item_sk, cs.cs_warehouse_sk)                 AS item_warehouse_pairs,
       round(sum(cs.cs_quantity) / 13 / (9000 * 5), 2)                   AS avg_weekly_units_per_pair,
       count(DISTINCT cs.cs_order_number, cs.cs_item_sk)                 AS distinct_order_item
FROM samples.tpcds_sf1.catalog_sales cs
JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = cs.cs_sold_date_sk
WHERE d.d_qoy = 4
GROUP BY d.d_quarter_name
ORDER BY d.d_quarter_name;

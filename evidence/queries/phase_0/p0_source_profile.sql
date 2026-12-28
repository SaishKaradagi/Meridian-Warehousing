-- Proves: size and quality of the quarter we chose (2002 Q4)
-- Expect: 585000 rows, 9000 items, 5 warehouses, 13 snapshots, 29205 null, 577 zero
SELECT count(*)                                  AS total_rows,
       count(DISTINCT i.inv_item_sk)             AS items,
       count(DISTINCT i.inv_warehouse_sk)        AS warehouses,
       count(DISTINCT d.d_date)                  AS weekly_snapshots,
       count_if(i.inv_quantity_on_hand IS NULL)  AS null_quantity,
       count_if(i.inv_quantity_on_hand = 0)      AS zero_quantity
FROM samples.tpcds_sf1.inventory i
JOIN samples.tpcds_sf1.date_dim d ON d.d_date_sk = i.inv_date_sk
WHERE d.d_quarter_name = '2002Q4';

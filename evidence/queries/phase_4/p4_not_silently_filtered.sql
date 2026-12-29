-- Did the pipeline store filtered or masked rows? The backing table shows what was really written.
-- Run it as a reader who is NOT in t08_pii_readers. Expect stored = source, while the value read through Gold is NULL
SELECT s.stock_rows AS source_rows, b.stock_rows AS stored_rows,
       s.stock_value AS source_value, b.stock_value AS stored_value,
       (SELECT sum(stock_value) FROM meridian_t08_dev.gold.fct_inventory_snapshot) AS value_i_can_read
FROM (SELECT count(*) AS stock_rows, sum(q.quantity_on_hand * i.wholesale_cost) AS stock_value
      FROM meridian_t08_dev.silver.inventory_snapshots q
      JOIN meridian_t08_dev.silver.items i
        ON i.item_key = q.item_key AND q.snapshot_date >= i.__START_AT
       AND (i.__END_AT IS NULL OR q.snapshot_date < i.__END_AT)) s
CROSS JOIN (SELECT count(*) AS stock_rows, sum(stock_value) AS stock_value
            FROM meridian_t08_dev.gold.__materialization_mat_21aca4ea_c16d_4624_9bf2_e4e3e66252dc_fct_inventory_snapshot_1) b;

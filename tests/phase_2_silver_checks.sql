-- Phase 2 checks beyond the evidence queries. Dev catalog shown.

-- 1. Silver inventory equals the source for the landed weeks: expect 0, 0
SELECT count_if(s.inv_item_sk IS NULL)                              AS not_in_source,
       count_if(NOT (s.inv_quantity_on_hand <=> v.quantity_on_hand)) AS different_quantity
FROM meridian_t08_dev.silver.inventory_snapshots v
LEFT JOIN samples.tpcds_sf1.inventory s
  ON s.inv_date_sk = v.date_key AND s.inv_item_sk = v.item_key AND s.inv_warehouse_sk = v.warehouse_key;

-- 2. Silver demand equals the source for the landed weeks and items: expect equal pairs
SELECT (SELECT count(*) FROM meridian_t08_dev.silver.sales_lines)          AS silver_lines,
       (SELECT sum(quantity_sold) FROM meridian_t08_dev.silver.sales_lines) AS silver_units,
       count(*)                                                             AS source_lines,
       sum(cs_quantity)                                                     AS source_units
FROM samples.tpcds_sf1.catalog_sales
WHERE cs_sold_date_sk BETWEEN (SELECT min(date_key) - 6 FROM meridian_t08_dev.silver.inventory_snapshots)
                          AND (SELECT max(date_key) FROM meridian_t08_dev.silver.inventory_snapshots)
  AND cs_item_sk IN (SELECT item_key FROM meridian_t08_dev.silver.inventory_snapshots)
  AND cs_warehouse_sk IS NOT NULL;

-- 3. Item versions: expect 17801 items with 1 version and 199 with 3.
--    200 items get a price change, but item 17101 has no price in the source, so nothing changes for it
SELECT versions, count(*) AS items
FROM (SELECT item_key, count(*) AS versions FROM meridian_t08_dev.silver.items GROUP BY item_key)
GROUP BY versions ORDER BY versions;

-- 4. Facts match exactly one item version on their date: expect 0, 0
SELECT count_if(versions = 0) AS no_version, count_if(versions > 1) AS several_versions
FROM (
  SELECT f.date_key, f.warehouse_key, f.item_key, count(i.item_key) AS versions
  FROM meridian_t08_dev.silver.inventory_snapshots f
  LEFT JOIN meridian_t08_dev.silver.items i
    ON i.item_key = f.item_key AND f.snapshot_date >= i.__START_AT
   AND (f.snapshot_date < i.__END_AT OR i.__END_AT IS NULL)
  GROUP BY ALL
);

-- 5. Zero stock at the latest snapshot per warehouse (input for the visual data prep)
SELECT warehouse_key, count_if(quantity_on_hand = 0) AS zero_items, count_if(quantity_on_hand IS NULL) AS not_counted
FROM meridian_t08_dev.silver.inventory_snapshots
WHERE snapshot_date = (SELECT max(snapshot_date) FROM meridian_t08_dev.silver.inventory_snapshots)
GROUP BY warehouse_key ORDER BY warehouse_key;

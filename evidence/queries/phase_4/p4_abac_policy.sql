-- Stretch goal. This table has no mask of its own: the policy on the schema masks the column because of its tag.
-- Expect mask_on_table = 0 and costs rounded to the nearest 10
SELECT item_key, wholesale_cost,
       (SELECT count(*) FROM meridian_t08_dev.information_schema.column_masks
        WHERE table_name = 'abac_demo_item_costs') AS mask_on_table
FROM meridian_t08_dev.gov.abac_demo_item_costs WHERE item_key IN (4, 157, 167) ORDER BY item_key;

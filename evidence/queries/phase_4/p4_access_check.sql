-- The same query for every access test. Run it again after each change of group or entitlement
SELECT is_account_group_member('t08_admins')      AS in_admins,
       is_account_group_member('t08_pii_readers') AS in_pii_readers,
       (SELECT array_join(sort_array(collect_list(concat(state, ' ', warehouse_key))), ', ')
          FROM meridian_t08_dev.gold.dim_warehouse) AS warehouses_visible,
       count(*)         AS stock_rows,
       sum(units_on_hand) AS units_on_hand,
       sum(stock_value) AS stock_value,
       (SELECT max(wholesale_cost) FROM meridian_t08_dev.gold.dim_item WHERE item_key = 4 AND is_current) AS cost_of_item_4
FROM meridian_t08_dev.gold.fct_inventory_snapshot
WHERE snapshot_date = DATE'2002-12-26';

-- Proves: all source warehouses are in one state (reason for demo states in dev)
-- Expect: five rows, all TN
SELECT w_warehouse_sk, w_warehouse_name, w_city, w_state
FROM samples.tpcds_sf1.warehouse
ORDER BY w_warehouse_sk;

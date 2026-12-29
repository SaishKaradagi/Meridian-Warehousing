-- Proves: the pipeline measures every quality rule on each update
-- Expect: failed records for item_key_present, quantity_not_negative, unique_key and quantity_counted
WITH events AS (
  SELECT origin.update_id, timestamp,
         explode(from_json(details:flow_progress:data_quality:expectations,
           'array<struct<name: string, dataset: string, passed_records: bigint, failed_records: bigint>>')) AS e
  FROM event_log(TABLE(meridian_t08_dev.silver.inventory_snapshots))
  WHERE event_type = 'flow_progress'
)
SELECT split_part(e.dataset, '.', -1)  AS silver_table,
       e.name                          AS rule,
       sum(e.passed_records)           AS passed,
       sum(e.failed_records)           AS failed
FROM events
WHERE update_id = (SELECT max_by(update_id, timestamp) FROM events)
GROUP BY ALL
ORDER BY silver_table, rule;

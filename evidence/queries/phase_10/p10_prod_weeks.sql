-- Proves: prod holds the weeks that were landed, and closing stock is taken from the newest one
-- Expect: 12 weeks after the scheduled run, 5000 rows in each, the last snapshot is 2002-12-19
SELECT count(DISTINCT snapshot_date)                       AS weeks_loaded,
       count(*) / count(DISTINCT snapshot_date)            AS rows_per_week,
       max(snapshot_date)                                  AS last_snapshot,
       (SELECT MEASURE(units_on_hand) FROM meridian_t08.gold.mv_inventory_kpis)  AS closing_units,
       (SELECT max_by(failed, checked_at) FROM (
          SELECT job_run_id, repair_count, max(checked_at) AS checked_at, count_if(status = 'FAIL') AS failed
          FROM meridian_t08.ops.quality_gate_results GROUP BY job_run_id, repair_count))  AS failed_checks_last_run
FROM meridian_t08.gold.fct_inventory_snapshot;

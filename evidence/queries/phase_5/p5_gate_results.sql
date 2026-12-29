-- Every attempt of the quality gate in the last three job runs. The failed attempt stays on record next to its repair
SELECT job_run_id, repair_count, date_format(max(checked_at), 'yyyy-MM-dd HH:mm') AS checked_at,
       count(*) AS checks, count_if(status = 'PASS') AS passed, count_if(status = 'FAIL') AS failed,
       array_join(collect_list(CASE WHEN status = 'FAIL' THEN concat(check_name, ': ', measured_value, ' > ', allowed_value) END), ', ') AS failure
FROM meridian_t08_dev.ops.quality_gate_results
GROUP BY job_run_id, repair_count
ORDER BY checked_at DESC
LIMIT 3;

-- The checks of the latest gate run: expect PASS on every line
SELECT check_name, checked_table, problem, measured_value, allowed_value, status
FROM meridian_t08_dev.ops.quality_gate_results
WHERE checked_at = (SELECT max(checked_at) FROM meridian_t08_dev.ops.quality_gate_results)
ORDER BY check_name, checked_table;

-- Proves: rejected rows are kept with the rule they broke
-- Expect: item_key_present, quantity_not_negative and unique_key for both facts
SELECT entity, rule, count(*) AS rejected_rows
FROM meridian_t08_dev.ops.quarantine
LATERAL VIEW explode(failed_rules) AS rule
GROUP BY entity, rule
ORDER BY entity, rule;

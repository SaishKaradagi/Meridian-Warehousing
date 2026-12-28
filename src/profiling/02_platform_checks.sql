-- Phase 0: platform checks. Run after creating the two groups.

-- 1. Which function sees groups created in workspace settings?
SELECT is_account_group_member('t08_admins')      AS account_fn_admins,
       is_member('t08_admins')                    AS workspace_fn_admins,
       is_account_group_member('t08_pii_readers') AS account_fn_pii_readers,
       is_member('t08_pii_readers')               AS workspace_fn_pii_readers;

-- 2. System schemas that are visible
SHOW SCHEMAS IN system;

-- 3. Readability: run one at a time and record success or the error
SELECT * FROM system.billing.usage LIMIT 1;
SELECT * FROM system.lakeflow.jobs LIMIT 1;
SELECT * FROM system.lakeflow.job_run_timeline LIMIT 1;
SELECT * FROM system.lakeflow.job_task_run_timeline LIMIT 1;
SELECT * FROM system.lakeflow.pipelines LIMIT 1;
SELECT * FROM system.query.history LIMIT 1;
SELECT * FROM system.access.table_lineage LIMIT 1;

# Meridian Warehousing

Project Meridian capstone, trainee 08, Package 07: inventory, demand and stock cover.
A governed lakehouse on Databricks Free Edition, built from `samples.tpcds_sf1` and deployed with Declarative Automation Bundles.

**Status:** Phase 2 complete in `dev`. Next: Phase 3, Gold and metric view.

## Environments

| Target | Catalog | Schedules | Deploys from |
|---|---|---|---|
| `dev` | `meridian_t08_dev` | Paused | Any phase branch |
| `prod` | `meridian_t08` | Active | `main` only |

Both catalogs hold the schemas `landing`, `bronze`, `silver`, `gold`, `gov` and `ops`, and the managed volume `landing.raw_files`.

```
databricks auth login --host <workspace-url> --profile meridian
databricks bundle validate -t dev
databricks bundle deploy -t dev
```

## Where each part is implemented

| Topic | Code | Result in Databricks |
|---|---|---|
| Medallion Architecture | `resources/schemas.yml`, `src/pipeline/` with one folder per layer | Schemas `landing`, `bronze`, `silver`, `gold` (Gold is filled in Phase 3) |
| Landing zone (managed volume) | `resources/volumes.yml`, `src/landing/` | `landing.raw_files` |
| Auto Loader | `src/pipeline/bronze/bronze_tables.py`, the `cloudFiles` reader | `bronze.*` streaming tables |
| Lineage columns | `src/pipeline/bronze/bronze_tables.py` | `_source_file`, `_ingested_at`, `_batch_number` |
| Expectations | `config/quality_rules.yml`, applied in `src/pipeline/silver/` | `meridian_t08_pipeline`, expectations of each Silver table |
| Quarantine | `src/pipeline/ops/quarantine.py` | `ops.quarantine` |
| SCD Type 2 (AUTO CDC) | `src/pipeline/silver/item_history.py` | `silver.items` |
| Visual data prep | `src/designer/vdp_zero_stock_items.designer.ipynb` | `gold.vdp_zero_stock_items`, job task `visual_data_prep` |
| Declarative pipeline | `resources/pipeline.yml` | Jobs & Pipelines, `meridian_t08_pipeline` |
| Orchestration | `resources/job.yml` | Jobs & Pipelines, `meridian_t08_job` |
| Bundle, dev and prod | `databricks.yml` | Both catalogs |
| Settings | `config/` | Read at run time |
| Evidence queries | `evidence/queries/`, one file per screenshot | Run by hand, not part of the pipeline |

## Data profile

Queries are in `src/profiling/`. Column names were confirmed with `DESCRIBE`.

| Table | Finding |
|---|---|
| `inventory` | Weekly snapshot, 1998-01-01 to 2002-12-26. 585,000 rows in a 13-week quarter: 9,000 items x 5 warehouses x 13 weeks. No duplicate keys. About 5% of quantities are null and about 0.1% are zero |
| `warehouse` | 5 rows, all in Williamson County, **Tennessee** |
| `item` | 18,000 `i_item_sk` for 9,000 `i_item_id`; an item id has 1 to 3 source versions. 48 null prices, 52 null wholesale costs |
| `catalog_sales` | About 126,000 order lines in each fourth quarter, about 41,000 in a first or second quarter. Order number plus item is unique. A few hundred null warehouses and quantities per quarter |
| `date_dim` | One row per calendar day |

Sensitive columns: `i_wholesale_cost` and the stock value derived from it.

## Design note

| Entity | Type | Grain |
|---|---|---|
| `fct_inventory_snapshot` | Fact, semi-additive | One row per snapshot week, warehouse and item |
| `fct_weekly_demand` | Fact, additive | One row per week, warehouse and item |
| `dim_item` | Dimension, SCD Type 2 | One row per item and price version |
| `dim_warehouse` | Dimension | One row per warehouse |
| `dim_date` | Dimension | One row per day |

Row-filter dimension: warehouse state, with a state-to-warehouse hierarchy.

### KPIs (draft, final in Phase 3)

| KPI | Definition |
|---|---|
| Units on hand | Sum across warehouses and items, taken at the last snapshot in the period |
| Stock value | Closing units x wholesale cost |
| Stock-out rate | Item-warehouse pairs with zero units / pairs with a counted quantity, at the closing snapshot |
| Weeks of cover | Closing units / average weekly demand |
| Slow-mover share | Threshold to be agreed |

## Design decisions

| Decision | Options considered | Reason for the choice |
|---|---|---|
| Quarter: 2002 Q4 | Any quarter from 1998 to 2002 | Fourth quarters have about three times the demand of first quarters, which gives weeks of cover a firmer base. 2002 Q4 is the latest, has 13 complete snapshots, and in the subset has zero stock in 4 of 5 warehouses |
| Subset: 1,000 items by hash of the item key | All 9,000 items; first 1,000 keys | 5,000 rows a week instead of 45,000. The hash is repeatable and does not favour low keys |
| One batch is one weekly snapshot | Random row split | A partial week would understate a closing balance |
| SCD2 business key: `i_item_sk` | `i_item_id` | Inventory and sales both reference `i_item_sk`. Using `i_item_id` would mix the source's own versions with the simulated price changes |
| Null quantity is kept and recorded | Quarantine it; treat it as zero | It means "not counted". Calling it zero would inflate stock-outs, and dropping it would hide a real source issue |
| Separate dev and prod catalogs | One catalog with prefixed schemas | Code is identical and only one variable changes |
| Bind the Section 5 objects in prod | Recreate them; reference them as variables | Keeps the existing objects and puts them under the bundle. `prevent_destroy` guards against removal |
| One pipeline for all layers | One pipeline per layer | Free Edition allows one active pipeline per type |
| Config-driven, Python only | Hard-coded values; mixed SQL and Python | Settings change without code edits, and one language covers every layer |

## Landing and Bronze

One job, `meridian_t08_job`, lands a batch and then updates the pipeline.

```
databricks bundle run meridian_job -t dev                            # land the next batch
databricks bundle run meridian_job -t dev --params batch_number=4    # land a chosen batch
```

| Part | Where | What it does |
|---|---|---|
| Settings | `config/entities.yml`, `config/landing.yml` | Entities, quarter, bad rows, price changes, demo states |
| Simulator | `src/landing/` | Writes one weekly snapshot per batch to `<volume>/<entity>/batch_NN/` |
| Bronze | `src/pipeline/bronze/bronze_tables.py` | One streaming table per configured entity, with `_source_file`, `_ingested_at` and `_batch_number` |
| Landing log | `ops.landing_log` | Rows landed per entity and batch, used for reconciliation |

| Decision | Options considered | Reason for the choice |
|---|---|---|
| Auto Loader (`cloudFiles`) | `COPY INTO`; full reload | Remembers which files it has read, so each update processes only new ones |
| All business columns stay text in Bronze | Infer types | A value of the wrong type is kept and judged in Silver, not lost at ingestion |
| Bad rows are extra copies of real rows | Damage real rows | The clean rows must equal the source, which makes Silver provable |
| `pipelines.reset.allowed` is false | Default | A full refresh would erase the append-only history |
| 30 days of deleted-file retention | Default of 7 | Time travel stays possible for the length of the project |
| `rows_per_batch` cannot change after batch 1 | Allow any value | A new size selects other items and breaks the closing balance |

**Result over three batches in `dev`:** Bronze equals the landing log for every entity and batch. Each update added one inventory file and 5,035 rows (5,000 real, 35 bad). All 15,000 real rows match the source quantity. Checks are in `tests/phase_1_bronze_checks.sql`.

## Silver

| Part | Where | What it does |
|---|---|---|
| Contract | `config/silver_contract.yml` | Business names, types and keys |
| Quality rules | `config/quality_rules.yml` | Each rule with its check, action and reason |
| Shared logic | `src/common/contract.py` | Casts, finds duplicates and lists the rules each row breaks |
| Facts | `src/pipeline/silver/fact_tables.py` | Keeps the usable rows, one per key |
| Dimensions | `src/pipeline/silver/dimension_tables.py` | Latest row per key |
| Item history | `src/pipeline/silver/item_history.py` | SCD Type 2 with AUTO CDC |
| Quarantine | `src/pipeline/ops/quarantine.py` | Every rejected fact row, with the rules it broke |

### Silver contract

| Table | Grain | Key | Main columns |
|---|---|---|---|
| `inventory_snapshots` | Snapshot date, warehouse, item | `date_key`, `warehouse_key`, `item_key` | `snapshot_date`, `quantity_on_hand` |
| `sales_lines` | Order and item | `order_number`, `item_key` | `sold_date`, `warehouse_key`, `quantity_sold` |
| `items` | Item and version | `item_key`, `__START_AT` | `current_price`, `wholesale_cost`, `__END_AT` |
| `warehouses` | Warehouse | `warehouse_key` | `warehouse_name`, `state` |
| `calendar` | Day | `date_key` | `calendar_date`, `month_number`, `quarter_name` |

### Quality rules on the facts

| Rule | Action | Reason |
|---|---|---|
| Types are readable | Drop | Text that does not fit its type cannot be trusted |
| Item key and warehouse key present | Drop | The row cannot be valued, matched to demand or secured |
| Date found in the calendar | Drop | Closing stock and weekly demand need a date |
| Quantity not negative | Drop | Physical stock cannot be below zero |
| Key is unique | Drop | A repeated row would count stock twice |
| Quantity present | Warn | An empty quantity means not counted, which is not zero |
| Lineage present | Fail | Without the source file, ingestion itself is broken |

"Drop" removes the row from Silver and keeps it in `ops.quarantine`.

| Decision | Options considered | Reason for the choice |
|---|---|---|
| Silver and quarantine read one checked view | Separate queries; `dropDuplicates` | Both use the same test results, so every Bronze row is in exactly one of them |
| Validity is tested before duplicates are ranked | Rank first | A bad copy could otherwise outrank the good row with the same key |
| Facts are materialized views | Streaming tables | Finding duplicates needs all rows of a key, across batches |
| SCD2 is ordered by the effective date | Load time | A fact must meet the price that was valid on its own date |
| Rules live in config | Rules in each table's code | They can be reviewed in one place, and quarantine cannot drift from Silver |

**Result over three batches in `dev`:**

| Fact | Bronze | Silver | Quarantine | Difference |
|---|---|---|---|---|
| `inventory_snapshots` | 15,105 | 15,000 | 105 | 0 |
| `sales_lines` | 2,602 | 2,493 | 109 | 0 |

- Both facts match the source in rows and quantity. The four extra sales rejections are source rows without a warehouse.
- No duplicate keys in any Silver table, and every inventory row meets exactly one item version.
- 199 items have three price versions. The simulator changes 200, but one of them has no price in the source.

Checks are in `tests/phase_2_silver_checks.sql`.

## Visual data prep

**Question:** which items are at zero stock in the latest snapshot of each warehouse?

Built in Lakeflow Designer, versioned in `src/designer/` and run by the job task `visual_data_prep`.

| Step | Operator | Purpose |
|---|---|---|
| `stock`, `stock_for_latest_date`, `warehouses`, `items` | Source | Read Silver |
| `latest_snapshot` | Aggregate | Latest date per warehouse |
| `latest_stock` | Join | Keep only the stock rows of that date |
| `add_warehouse`, `add_item` | Join | Add warehouse name and state, product name and category |
| `zero_stock_only` | Filter | Quantity is zero, and the item version is current |
| `final_columns`, `sort_rows` | Select, Sort | Final layout |
| `save_to_gold` | Output | Replace `gold.vdp_zero_stock_items` |

| Decision | Options considered | Reason for the choice |
|---|---|---|
| The parameter is the catalog | A stock threshold | One canvas serves dev and prod, and the job passes the value |
| Latest date per warehouse | One latest date for all | A warehouse that reports late still shows its own last count |
| Replace the table on each run | Append | The question is about the latest state only |

**Generated code:** Designer writes one cell per operator. The filter becomes `quantity_on_hand = 0 AND __END_AT IS NULL`, and the output catalog is read from the job parameter at run time.

**Result in `dev`:** 4 items: two in warehouse 3, one in warehouse 4 and one in warehouse 5. A separate SQL query over Silver returns the same rows.

### Quota engineering

| Lever | Effect |
|---|---|
| One quarter | 585,000 rows instead of 11.7 million |
| 1,000 of 9,000 items | 65,000 rows in the quarter, 5,000 per batch |
| Five demand columns | `catalog_sales` has 34 |
| Incremental, triggered updates | Only new files are read, and compute stops afterwards |

## Platform checks

- The repository is connected to the workspace as a Git folder.
- `is_account_group_member` and `is_member` both recognise groups created in workspace settings. The project uses `is_account_group_member`.
- System tables readable: `billing.usage`, `query.history` (rows returned); `lakeflow.jobs`, `lakeflow.job_run_timeline`, `lakeflow.job_task_run_timeline`, `lakeflow.pipelines`, `access.table_lineage` (readable, still empty because nothing has run yet).

## Deviations from the brief

| Deviation | Reason |
|---|---|
| Extra catalog `meridian_t08_dev` | Two bundle targets in one Free Edition workspace need separate data |
| Bundle created in Phase 0, not Phase 5 | Every object is deployed as code from the start |
| Demo warehouse states in `dev` only | All 5 source warehouses are in Tennessee, so a state filter cannot restrict anything on the real data. `prod` keeps the real states and restricts by warehouse. `dev` assigns demo states (1 and 2 = TN, 3 and 4 = GA, 5 = KY) to prove the state level works with the same security code. One setting per target controls it. Rejected: real data only (state restriction could not be shown) and demo states everywhere (prod would hold invented values) |

## Documentation used

- [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)
- [Bundle deployment modes](https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes)
- [Bundle resources](https://docs.databricks.com/aws/en/dev-tools/bundles/resources)
- [Bundle commands](https://docs.databricks.com/aws/en/dev-tools/cli/bundle-commands)
- [Pipeline table reference](https://docs.databricks.com/aws/en/ldp/developer/ldp-python-ref-table)
- [Pipeline properties](https://docs.databricks.com/aws/en/ldp/properties)
- [Creating tables in a loop](https://docs.databricks.com/aws/en/ldp/developer/python-dev)
- [Auto Loader and CSV options](https://docs.databricks.com/aws/en/spark/api-options)
- [Expectations](https://docs.databricks.com/aws/en/ldp/expectations)
- [AUTO CDC and SCD Type 2](https://docs.databricks.com/aws/en/ldp/cdc)
- [Pipeline event log](https://docs.databricks.com/aws/en/ldp/monitor-event-logs)
- [Lakeflow Designer](https://docs.databricks.com/aws/en/designer/)
- [Lakeflow Designer parameters](https://docs.databricks.com/aws/en/designer/parameters)
- [Table history and time travel](https://docs.databricks.com/aws/en/delta/history)
- [is_account_group_member](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_account_group_member)

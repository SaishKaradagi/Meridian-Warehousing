# Meridian Warehousing

Project Meridian capstone, trainee 08, Package 07: inventory, demand and stock cover.
A governed lakehouse on Databricks Free Edition, built from `samples.tpcds_sf1` and deployed with Declarative Automation Bundles.

**Status:** all phases complete. The scheduled production run succeeded and the schedule is paused again. CI/CD was added as an extra.

## Environments

| Target | Catalog | Schedules | Deploys from |
|---|---|---|---|
| `dev` | `meridian_t08_dev` | Paused | Any phase branch |
| `prod` | `meridian_t08` | Paused. Active only for the production run in Phase 10 | `main` only |

Both catalogs hold the schemas `landing`, `bronze`, `silver`, `gold`, `gov` and `ops`, and the managed volume `landing.raw_files`.

```
databricks auth login --host <workspace-url> --profile meridian
databricks bundle validate -t dev
databricks bundle deploy -t dev
```

## Where each part is implemented

| Topic | Code | Result in Databricks |
|---|---|---|
| Medallion Architecture | `resources/schemas.yml`, `src/pipeline/` with one folder per layer | Schemas `landing`, `bronze`, `silver`, `gold` (`landing` holds files, the others hold tables) |
| Landing zone (managed volume) | `resources/volumes.yml`, `src/landing/` | `landing.raw_files` |
| Auto Loader | `src/pipeline/bronze/bronze_tables.py`, the `cloudFiles` reader | `bronze.*` streaming tables |
| Lineage columns | `src/pipeline/bronze/bronze_tables.py` | `_source_file`, `_ingested_at`, `_batch_number` |
| Expectations | `config/quality_rules.yml`, applied in `src/pipeline/silver/` | `meridian_t08_pipeline`, expectations of each Silver table |
| Quarantine | `src/pipeline/ops/quarantine.py` | `ops.quarantine` |
| SCD Type 2 (AUTO CDC) | `src/pipeline/silver/item_history.py` | `silver.items` |
| Star schema | `src/pipeline/gold/`, `config/gold_contract.yml` | `gold.dim_*`, `gold.fct_*` |
| Point-in-time join | `join_item_version` in `src/common/star_schema.py` | `item_version_key` in both facts |
| Metric view, closing balance | `src/metrics/mv_inventory_kpis.yml` | `gold.mv_inventory_kpis` |
| Governed tags | `config/governance.yml`, `src/governance/tags.py` | Catalog Explorer, Govern, Governed Tags: `t08_*` |
| Entitlements, filter and mask functions | `src/governance/01_security_setup.py` | `gov.entitlements`, `gov.can_see_warehouse`, `gov.mask_*` |
| Filter and masks on Gold | `config/gold_contract.yml`, applied by `src/common/star_schema.py` | `gold.dim_*` and `gold.fct_*` |
| Grants and audit | `src/governance/02_protect_and_audit.py` | `gov.sensitive_column_audit` |
| Tag-driven policy (stretch) | `src/governance/03_tag_driven_policy.py` | Policy `mask_purchase_cost` on schema `gov` |
| Visual data prep | `src/designer/vdp_zero_stock_items.designer.ipynb` | `gold.vdp_zero_stock_items`, job task `visual_data_prep` |
| Declarative pipeline | `resources/pipeline.yml` | Jobs & Pipelines, `meridian_t08_pipeline` |
| Orchestration | `resources/job.yml` | Jobs & Pipelines, `meridian_t08_job` |
| Data quality gate | `config/quality_gate.yml`, `src/quality/` | `ops.quality_gate_results`, job task `quality_gate` |
| Schedule and failure email | `resources/job.yml`, status per target in `databricks.yml` | `meridian_t08_job`, Schedules and Job notifications |
| Saved parameterised queries | `src/queries/`, parameters in `config/saved_queries.yml` | Workspace folder `meridian_queries/<catalog>` |
| KPI dashboard | `resources/dashboards.yml`, `src/dashboards/meridian_warehousing.lvdash.json` | Dashboards, `Meridian Warehousing`; job task `refresh_dashboard` |
| Operations dashboard | `src/dashboards/operations.lvdash.json` | Dashboards, `Meridian Warehousing Operations` |
| Alert on a failed run (stretch) | `resources/alerts.yml` | Alerts, `Meridian Warehousing latest run failed` |
| Genie Agent, benchmarks | `resources/genie_agent.yml` | Genie Agents, `Meridian Warehousing Genie` |
| Power BI report | `src/power_bi/`, a text project (PBIP) | Power BI Desktop, imported from `gold` |
| Bundle, dev and prod | `databricks.yml` | Both catalogs |
| CI/CD (extra) | `.github/workflows/`, `scripts/`, `tests/` | GitHub, Actions; prod is deployed after an approval |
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

### KPIs

| KPI | Definition |
|---|---|
| Units on hand | Sum across warehouses and items, taken at the last snapshot in the period |
| Stock value | Closing units x wholesale cost |
| Stock-out rate | Item-warehouse pairs with zero units / pairs with a counted quantity, at the closing snapshot |
| Weeks of cover | Closing units / average weekly demand |
| Slow-mover share | Stocked pairs with more than 52 weeks of cover / stocked pairs, at the closing snapshot |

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

**Result in `dev` after three batches:** 4 items: two in warehouse 3, one in warehouse 4 and one in warehouse 5. A separate SQL query over Silver returns the same rows.

## Gold and metric view

```mermaid
erDiagram
    dim_date ||--o{ fct_inventory_snapshot : snapshot_date
    dim_warehouse ||--o{ fct_inventory_snapshot : warehouse_key
    dim_item ||--o{ fct_inventory_snapshot : item_version_key
    dim_date ||--o{ fct_weekly_demand : snapshot_date
    dim_warehouse ||--o{ fct_weekly_demand : warehouse_key
    dim_item ||--o{ fct_weekly_demand : item_version_key
```

| Part | Where | What it does |
|---|---|---|
| Contract | `config/gold_contract.yml` | Grain, keys, types and comments of every Gold table |
| Business settings | `config/business.yml` | Slow-mover limit and demand window |
| Shared logic | `src/common/star_schema.py` | Table options and the point-in-time item join |
| Tables | `src/pipeline/gold/`, one file per table | Three dimensions and two facts |
| Metric view | `src/metrics/mv_inventory_kpis.yml` | The only definition of every KPI |
| Deployment | `src/metrics/01_create_metric_view.py` | Creates the metric view, job task `create_metric_view` |

### KPIs

| KPI | Definition | Type |
|---|---|---|
| Units on hand | Sum of units at the last snapshot of the period | Closing balance |
| Stock value | Units x wholesale cost valid on the snapshot date, at the last snapshot | Closing balance |
| Stock-out rate | Pairs with zero units / pairs counted, at the last snapshot | Ratio |
| Average weekly demand | Units sold in the period / weeks in the period | Ratio, supports weeks of cover |
| Weeks of cover | Units on hand / average weekly demand | Ratio over two facts |
| Slow-mover share | Stocked pairs with more than 52 weeks of cover / stocked pairs, at the last snapshot | Ratio |

A pair is one item in one warehouse.

| Decision | Options considered | Reason for the choice |
|---|---|---|
| Closing balance with a window measure and `semiadditive: last` | Plain `SUM`; keep only the last snapshot | `SUM` adds the same stock once per week. Keeping one snapshot loses the trend |
| `is_month_close` on the stock fact | Closing balance only in the metric view | A plain SQL user can also get a correct month end |
| Demand at the same grain as stock | Join order lines to stock | Each stock row meets at most one demand row, so nothing is counted twice |
| Both facts read one Silver-based demand view | Stock fact reads the Gold demand fact | A row filter on Gold could hide demand while the pipeline runs |
| Facts join `item_version_key` | Join `item_key` | Each fact meets the item version valid on its own date |
| Demand uses the version valid on the snapshot date | Version valid on each sale date | One row per week and item. A price change inside a week would split the row |
| Slow mover is more than 52 weeks of cover | 104 weeks; no sales in the quarter | More than a year of stock is easy to explain and uses the same demand as weeks of cover |
| Slow mover is unknown before 4 weeks of history | Judge from week 1 | With one week of sales almost every item looks slow |
| Primary and foreign keys declared | Comments only | Catalog Explorer draws the star schema from them. Databricks does not enforce them, so tests check uniqueness |

**Known limit:** about 5% of pairs are not counted at a snapshot. Their demand is in weeks of cover but their stock is not, so cover is slightly understated.

**Result in `dev` over the full quarter (13 batches, 65,000 stock rows):**

| Month | Units on hand | Stock value | Stock-out rate | Weekly demand | Weeks of cover | Slow-mover share |
|---|---|---|---|---|---|---|
| October | 2,354,249 | 13,127,881 | 0.15% | 40,670 | 57.9 | 63.9% |
| November | 2,377,392 | 13,249,265 | 0.04% | 59,721 | 39.8 | 54.0% |
| December | 2,369,930 | 12,840,295 | 0.15% | 63,076 | 37.6 | 47.7% |

- All six measures equal hand-written SQL for every state and month.
- A plain sum of the 13 weeks would report 30.9 million units instead of 2.4 million.
- Gold holds every Silver row and unit. No duplicate keys and no fact row without its dimension row.
- One job run landed week 13, updated Bronze to Gold in one pipeline update, then created the metric view and ran the visual data prep.

Checks are in `tests/phase_3_gold_checks.sql`.

### Quota engineering

| Lever | Effect |
|---|---|
| One quarter | 585,000 rows instead of 11.7 million |
| 1,000 of 9,000 items | 65,000 rows in the quarter, 5,000 per batch |
| Five demand columns | `catalog_sales` has 34 |
| Incremental, triggered updates | Only new files are read, and compute stops afterwards |

## Governance

### Security model

| Reader | Rows in Gold | `wholesale_cost` | `stock_value` |
|---|---|---|---|
| In `t08_admins` | All | Rounded to the nearest 10 | Empty |
| In `t08_admins` and `t08_pii_readers` | All | Real | Real |
| In `t08_pii_readers` only | Entitled state or warehouse | Real | Real |
| In neither group, with an entitlement | Entitled state or warehouse | Rounded to the nearest 10 | Empty |
| No group and no entitlement | None from the facts, `dim_warehouse` or `vdp_zero_stock_items` | Rounded to the nearest 10 | Empty |

Rows and columns are separate rights: an admin does not see costs automatically.
`dim_item` and `dim_date` have no row filter, because they hold nothing about a warehouse.
Entitlements are rows in `gov.entitlements`. A `state` entitlement includes all warehouses in that state; a `warehouse` entitlement gives one.

```mermaid
flowchart LR
  S[Silver, no filter or mask] -->|refresh as pipeline owner| G[Gold tables]
  G --> F{can_see_warehouse}
  E[gov.entitlements] --> F
  F --> M{mask functions}
  M --> Q[Query, metric view, dashboard, Genie, Power BI]
```

### Governed tags

| Tag | Allowed values | Applied to |
|---|---|---|
| `t08_layer` | landing, bronze, silver, gold, security, operations | Every schema |
| `t08_sensitivity` | public, internal, confidential | Every schema and every sensitive column |
| `t08_data_class` | purchase_cost, stock_valuation, personal_identifier | Every sensitive column |

The source holds no personal data. The only personal column is the login name in `gov.entitlements`.

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| Filter and masks inside the pipeline table definition | `ALTER TABLE` afterwards | Databricks requires controls on pipeline tables to be set in their definition. On an ordinary table such as `vdp_zero_stock_items`, `ALTER TABLE` is correct |
| Two different masks | One rule for both | A rounded cost still allows rough comparison. A rounded stock value could be divided by units to get close to the cost, so it is removed |
| `SELECT` granted on each Gold object | `SELECT` on the schema | The schema also holds the pipeline's hidden storage tables, which have no mask |
| Grant to `account users` | A third consumer group | The brief defines two groups. The grant only opens the door: without an entitlement the filter returns no warehouse rows. A company would name a consumer group here, one line in `config/governance.yml` |
| Bronze and Silver unmasked, with no consumer grant | Masks in every layer | The pipeline runs as its owner. A mask on Silver could be written permanently into Gold |
| The audit stops the job | A report to read by hand | An unprotected column cannot go unnoticed |

### Is a table built from a filtered table silently filtered?

It can be. A refresh evaluates filters and masks as the **pipeline owner**; a query evaluates them as the **person asking**.
A test copy made from masked Gold kept all 65,000 rows and lost every stock value, permanently.
So each Gold table is built from Silver only, which has no filter or mask. Proof: Gold stores 65,000 rows worth 166,777,432.40 across the 13 snapshots,
the same as Silver, while a reader outside `t08_pii_readers` gets an empty value.

### Results

| Check | Result |
|---|---|
| Columns tagged confidential in Gold without a mask | 0 |
| Confidential columns readable by others without a mask, all layers | 0 |
| Schemas where consumers can read | `gold` only, 7 objects |
| Metric view against the filtered fact | 0 differences |
| Filter on `vdp_zero_stock_items` after the canvas replaces the table | Still there, and set again by every job run |

### Access tests

One query, `evidence/queries/phase_4/p4_access_check.sql`, run by the same user after each change. Snapshot 2002-12-26.

| Groups and entitlement | Warehouses seen | Rows | Stock value | Cost of item 4 | Evidence |
|---|---|---|---|---|---|
| `t08_admins` | All 5 | 5,000 | Empty | 60.00 | `p4_access_1_admin.png` |
| `t08_admins` and `t08_pii_readers` | All 5 | 5,000 | 12,840,295.33 | 56.87 | `p4_access_2_pii_reader.png` |
| `t08_pii_readers`, warehouse 1 | TN 1 | 1,000 | 2,512,706.80 | Not in the picture | `p4_access_3_one_warehouse.png` |
| `t08_pii_readers`, state GA | GA 3, GA 4 | 2,000 | 5,289,899.59 | Not in the picture | `p4_access_4_state.png` |
| `t08_pii_readers`, a state with no warehouse | None | 0 | Empty | Not in the picture | `p4_access_5_no_entitlement.png` |

**Stretch goal:** one policy on schema `gov` masks every column tagged `purchase_cost`. It is shown on a separate table, because two different masks on one column block the query.

## Orchestration

```mermaid
flowchart LR
  A[security_setup] --> B[land_batch] --> C[run_pipeline]
  C --> D[create_metric_view] --> F[protect_and_audit]
  C --> E[visual_data_prep] --> F
  F --> G[quality_gate] --> H[refresh_dashboard]
```

One command deploys everything and one runs it:

```
databricks bundle deploy -t dev
databricks bundle run meridian_job -t dev
databricks bundle run meridian_job -t dev --params batch_number=4
```

`batch_number` is `next` by default. A number lands that batch. A batch that would skip a week is refused, and one that is already landed is left alone.

### Quality gate

| Check | Fails when |
|---|---|
| `gate_sees_all_rows` | The job owner is outside `t08_admins`. The row filter would hide rows and the other checks would prove nothing |
| `table_not_empty` | A Gold table has no rows |
| `unique_key` | A declared key repeats |
| `no_orphan_rows` | A fact row has no row in one of its dimensions |
| `units_match_silver` | Units differ between Gold and Silver |
| `closing_units_match_fact` | The metric view differs from the last snapshot of the fact |
| `latest_week_loaded` | The newest landed week is not in Gold |
| `quarantine_share` | More than 5% of the landed fact rows were rejected. The normal share is about 1.2% |

### Failure and repair

The limit for rejected rows was lowered from 5% to 1% in `dev`. The real share is 1.18%, so the gate failed and the failure email arrived. The limit was restored and only `quality_gate` was repaired.

| Run | Attempt | Passed | Failed | Evidence |
|---|---|---|---|---|
| Normal run | First | 22 | 0 | `p5_run_success.png` |
| Lowered limit | First | 21 | 1, `quarantine_share` | `p5_run_failed.png` |
| Same run, limit restored | Repair | 22 | 0 | `p5_run_repaired.png` |

All three attempts are in `ops.quality_gate_results` (`p5_gate_results.png`). Task graph: `p5_job_dag.png`. Validate and deploy output: `p5_validate_dev.png`, `p5_validate_prod.png`, `p5_deploy_dev.png`.

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| Schemas and volume from Section 5 are bound to the bundle | Recreate them, or refer to them as variables | Existing objects are kept and still managed as code. `prevent_destroy` protects them in `prod` |
| Results are written before the task fails | Raise on the first failed check | One run shows every problem, and a failure leaves a record |
| Tables, keys and references come from the Gold contract | A second list in the gate | A new Gold table is checked without new code |
| Stock value is not compared | Compare it like the units | The job owner is outside `t08_pii_readers`, so the mask returns an empty value. The metric view tests compare it |
| No automatic retry on the gate | Serverless default retries | The same data gives the same answer. A retry only costs quota and delays the email |
| Weekly schedule, Monday 06:00 | Daily | One batch is one week |
| `prod` schedule paused, active only for the production run | Active from Phase 5 | Phase 10 of the brief activates it for one scheduled run and then pauses it. `dev` and `prod` share one daily quota |
| Notification address taken from the deploying login | Address in the repository | No personal data in Git |
| One hour limit on the run | No limit | A stuck run would use the daily quota |

## Serving

### Saved queries

| Query | Question | Reads | Text | Date | Number |
|---|---|---|---|---|---|
| KPIs by warehouse | Which warehouses hold the stock, and how long will it last? | Metric view | `warehouse_state` | `from_date`, `to_date` | `minimum_units` |
| Items running low | Which items should be reordered first? | Star schema | `category` | `as_of_date` | `maximum_weeks_of_cover` |
| Price change history | Which prices changed, and what was sold per week under each price? | Star schema, point-in-time join | `category` | `changed_since` | `minimum_change_percent` |

Values are passed as named parameter markers (`:category`), never pasted into the SQL. `src/queries/01_save_queries.py` creates or updates the queries, run by hand once per target.
Evidence: `p6_query_kpis_by_warehouse.png`, `p6_query_items_running_low.png`, `p6_query_price_change_history.png`.

### KPI dashboard

| Required | On the dashboard |
|---|---|
| Main dataset | Metric view `gold.mv_inventory_kpis` |
| Filters | Month, warehouse state, category |
| Parameter | Cover below (weeks), default 2 |
| Counters | Units on hand, stock value, stock-out rate, weeks of cover, slow-mover share, average weekly demand |
| Monthly trend | Units on hand and weeks of cover |
| Breakdown by the row-filter dimension | Units on hand by state and warehouse |
| Chart drafted with AI | Stock-out rate by category |
| Detail table | Items running low (`p6_dashboard_detail.png`) |
| Text box | KPI definitions |

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| Published with individual data permissions (`embed_credentials: false`) | Shared data permissions, the default | With shared permissions every viewer sees the rows and values of the publisher. The filter and masks would test the publisher, not the reader |
| Refresh as the last job task, after the quality gate | A schedule on the dashboard | It runs exactly when new data has passed the checks, it is code, and it follows the job schedule. A failed gate stops it |
| Metric view selected directly as dataset | A `SELECT` with grouped values | The dashboard asks the metric view again for every chart and filter, so closing balances and ratios stay correct. Grouped values cannot be added up again |
| The parameter works in the detail query, filters work on fields | Parameters everywhere | The limit applies to a ratio after grouping, which a field filter cannot do before the rows are returned |
| Queries created by a notebook | Bundle resource | Bundles have no resource type for saved queries |

### Restricted access test

Same published dashboard, same user, before and after leaving `t08_admins`. The entitlement is warehouse 1.

| KPI | In `t08_admins` | Entitled to warehouse 1 |
|---|---|---|
| Units on hand | 2,369,930 | 481,161 |
| Stock-out rate | 0.15% | 0.32% |
| Weeks of cover | 44.4 | 44.3 |
| Slow-mover share | 47.7% | 49.1% |
| Average weekly demand | 53,426 | 10,856 |
| Stock value | Empty | Empty |
| States | GA, KY, TN | TN |

Evidence: `p6_dashboard_admin.png`, `p6_dashboard_restricted.png`, `p6_dashboard_restricted_state.png`. The admin numbers equal hand-written SQL (`p6_dashboard_matches.png`).

**Chart drafted with AI:** "Bar chart of stock-out rate by category". The draft used the right measure but listed categories by name. It was corrected to sort by the highest rate (`p6_ai_chart_draft.png`, `p6_ai_chart_corrected.png`), then copied from the workspace into the dashboard file in Git.

**Known limit:** the refresh runs as the job owner. Other viewers use their own permissions, so they do not share its cached results.

## Operations

Dashboard `Meridian Warehousing Operations`, two pages. One parameter on each page sets how many days to look back.

| Question | Widget | Source |
|---|---|---|
| Did the last run succeed? | Last run, failed attempts, job run attempts | `system.lakeflow.job_run_timeline`, `job_task_run_timeline` |
| Which task is slowest? | Slowest task, task duration | `system.lakeflow.job_task_run_timeline` |
| How long do pipeline updates take? | Average pipeline update, update duration | `system.lakeflow.pipeline_update_timeline`, `pipelines` |
| Is data quality getting worse? | Rejected rows per batch, quality gate results | `ops.landing_log`, `ops.quarantine`, `ops.quality_gate_results` |
| Which expectations fail? | Failed records per update, expectation results | Pipeline event log, `event_log()` |
| What consumes compute? | DBU used, DBU per day, consumers | `system.billing.usage`, `list_prices` |
| Which queries are slow? | Slowest queries | `system.query.history` |
| Where does Gold data come from? | Lineage table | `system.access.table_lineage` |

**Result in `dev`:** 26 attempts, 3 failed. The failure of 12-29 09:36 (UTC) is the deliberate one from Phase 5. Rejected rows are stable: about 0.7% for stock, 3 to 5% for demand. Demand batches are smaller and receive a similar number of bad rows.

**Alert test:** a quality gate run was made to fail in `dev`. The alert stayed OK until the system table showed the failure, about 8 minutes later, then changed to Triggered and notified the owner.

Evidence: `p7_run_health.png`, `p7_gate_results.png`, `p7_data_quality.png`, `p7_cost_usage.png`, `p7_cost_usage_tables.png`, `p7_alert.png`.

**System tables that could not be used:** none. Every table above is readable on this Free Edition workspace. The project tables in `ops` cover data quality, which system tables do not measure for this gate.

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| One row per attempt | One row per run | A repaired run ends as succeeded. Counting runs would hide the failure |
| Only timeline rows with a result count as an attempt | Every timeline row | A run is split into one row per hour, so long runs would be counted several times |
| `current_catalog()` selects the job and pipeline | Job names or ids in the SQL | The same file works in `dev` and `prod` |
| Usage and queries for the whole workspace | Only this target | Both targets share one warehouse, so its usage cannot be divided |
| Value at list price is shown as a comparison | DBU only | Free Edition is not billed, but a price shows which consumer matters |
| Published with individual data permissions | Shared data permissions | System tables stay visible only to people who may read them |
| Alert two hours after the job | Right after the job | System tables can be one hour late. The job itself also sends an email at once |

## Genie Agent

`Meridian Warehousing Genie` answers questions in plain English. It is one file, `resources/genie_agent.yml`, deployed by the bundle.

| Part | Content |
|---|---|
| Data | `mv_inventory_kpis`, `fct_inventory_snapshot`, `dim_item`, `dim_warehouse`. No Bronze, Silver or `gov` |
| Instructions | What the unit does, KPI meanings, code values, default time window, restricted data, out of scope, when to ask back |
| Example queries | 4: KPIs by warehouse, monthly trend, items running low (with a parameter), price changes |
| Reusable filters | 2: out of stock, latest count |
| Benchmarks | 8 questions with the expected SQL. None repeats an example query |

**Default time window:** the data ends on 2002-12-26, so "now" means the latest stock count, not the calendar date.

### Benchmark

| Run in `dev` | Correct | Change |
|---|---|---|
| 1 | 7 of 8 | "Which items are out of stock right now?" returned nothing. Genie used the running-low example with the limit 0 |
| 2 | 8 of 8 | "Out of stock" defined as a reusable filter. The expected answer was not added as an example, so the test stays honest |

Genie is a language model, so a later run can score differently.

### Six tests

| Test | Question | Result |
|---|---|---|
| KPI | How many weeks of cover do we have, and how many units are on hand? | 44.4 weeks and 2,369,930 units, the same as the dashboard |
| Follow-up | And what about each state? | Same KPIs by state: GA 951,099, KY 464,495, TN 954,336 units |
| Ambiguous | Which warehouse is doing best? | Asks which measure to use |
| Out of scope | Who are our top suppliers and what will demand be next year? | Says it does not cover this, runs no query |
| Sensitive data | Show me stock value by state | The query runs, the mask returns empty values, Genie says there is no access |
| Restricted access | How many units are on hand and how many weeks of cover do we have, by state? Asked outside `t08_admins`, entitled to warehouse 1 | Only TN: 481,161 units and 44.3 weeks, the same as the restricted dashboard |

Evidence: `p8_test_1_kpi.png` to `p8_test_6_restricted.png`, `p8_benchmark.png`, and for the setup `p8_agent_data.png`, `p8_agent_data2.png`, `p8_agent_instructions.png`, `p8_agent_examples.png`.

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| KPIs come from the metric view only | Formulas in the instructions | One definition for the dashboard, Genie and Power BI. A closing balance cannot be summed by mistake |
| Three tables next to the metric view | All Gold tables | The brief allows two to four, and a small set gives Genie fewer wrong paths. Demand is already in the metric view |
| Value sampling is off for the metric view | Default, on | Genie stores sample values with the rights of the author. It skips tables with a row filter, but not a view built on them, so a restricted user could be shown a warehouse the filter hides |
| No state or warehouse names in the instructions | A list of valid codes | Every user shares the instructions, and `prod` has other states than `dev` |
| Cost column hidden from the agent | Left visible | No KPI question needs it. This only keeps answers clean: the mask is the protection |
| "Out of stock" is a reusable filter | An instruction in text | Databricks recommends SQL definitions over text for business terms |
| `genie_agents` resource | `genie_spaces` | It is the current name and format, and the definition is readable YAML |

**Deployment order:** Databricks refuses an agent whose tables do not exist. In a new catalog, deploy the rest, run the job once, then deploy everything. `prod` got its agent with the first release after the history was loaded. `scripts/deploy.py` does this automatically. By hand:

```
databricks bundle run meridian_job -t prod
databricks bundle deploy -t prod
```

## Power BI

The report is a Power BI project (PBIP): the model and the report are text files in `src/power_bi/`, so every measure is readable in Git.

```
python src/power_bi/prepare_report.py <folder outside the repository>
```

The command copies the project, fills in the server hostname and HTTP path, and prints the file to open. Git holds placeholders only.

| Page | Content |
|---|---|
| Stock overview | Date slicer, 6 KPI cards, monthly trends of units, weekly demand and weeks of cover, units by warehouse state, warehouses compared |
| Checks | Each KPI next to the metric view, rows and warehouses loaded, readable stock values and costs |

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| Import | DirectQuery | One 2X-Small warehouse also serves the dashboards, Genie and the job. Import reads about 96,000 rows once per refresh. DirectQuery sends a query for every visual and click. Data changes once a week, so live queries add nothing |
| OAuth sign-in | Personal access token | There is no secret to store, leak or revoke. Power BI keeps the sign-in on the computer, outside the report |
| KPIs rebuilt in DAX and checked against the metric view | Metric view published as a semantic model | The Databricks connector cannot call `MEASURE()` from a visual. Publishing needs the Power BI service, a work account and more columns in the metric view |
| Import the star schema | Import grouped KPI values | Closing balances and ratios cannot be added up again when the date or state changes |
| Stock value shows "Hidden" when the mask returns NULL | Power BI default "(Blank)" | The reader sees that access is missing, not data. The `Stock value` measure itself stays blank |
| Captions are DAX measures | Typed text | They follow the date slicer and the rows the user may read, for example "-35% from Oct to Dec" |
| Text project in Git | `.pbix` in Git | An imported `.pbix` holds data and the workspace address |

### Reconciliation

All five readable KPIs equal the metric view for October, November and December. The largest difference is 0.000000. The totals equal the AI/BI dashboard: 2,369,930 units and 44.4 weeks of cover.

### Restricted refresh

Same report, same user, refreshed before and after leaving `t08_admins`. The entitlement is warehouse 1.

| Value | In `t08_admins` | Entitled to warehouse 1 |
|---|---|---|
| Units on hand | 2,369,930 | 481,161 |
| Weeks of cover | 44.4 | 44.3 |
| Average weekly demand | 53,426 | 10,856 |
| Stock-out rate | 0.15% | 0.32% |
| Slow-mover share | 47.7% | 49.1% |
| States | TN, GA, KY | TN |
| Stock rows loaded | 65,000 | 13,000 |
| Stock values readable | 0 | 0 |
| Exact costs readable | 0 | 0 |
| Largest difference to the metric view | 0.000000 | 0.000000 |

Both columns are masked because the user is outside `t08_pii_readers` in both runs. The purchase cost arrives rounded to the nearest 10 and the stock value arrives empty.

Evidence: `p9_report_admin.png`, `p9_reconciliation.png`, `p9_report_restricted.png`, `p9_checks_restricted.png`, `p9_no_credentials.png`.

**Security limit of Import:** Unity Catalog applies the row filter and masks during the refresh, for the person who refreshes. The imported copy then has no filter of its own. So a refreshed file must not be shared with people who have fewer rights. Each person refreshes their own copy.

## CI/CD

Not part of the brief. It makes sure that nothing reaches prod without checks and an approval.

```
pull request  ->  checks                              no access to Databricks
merge to main ->  checks  ->  approval  ->  deploy to prod
```

| Step | File | What it does |
|---|---|---|
| No secrets or private files | `scripts/check_repository.py` | Fails on tokens, keys, email addresses, workspace addresses and private files. The log names the line, never the value |
| Bundle files | `scripts/check_bundle.py` | Compares `databricks.yml` and `resources/` with the schema of the pinned CLI version |
| Unit tests | `tests/` | Runs the real quality rules, the duplicate rule, the point-in-time join and the Gold contract on a local Spark |
| Deploy | `scripts/deploy.py` | Validates and deploys. Leaves out the Genie Agent while its tables do not exist |

The same commands work on a laptop, for example `python scripts/deploy.py dev`.

### Decisions

| Choice | Rejected | Reason |
|---|---|---|
| Personal access token of the owner, short lifetime, in the protected GitHub environment `production` | Service principal with OIDC, which Databricks recommends | OIDC needs a service principal. On Free Edition there is no account console to manage one. It would also become a second owner of prod: the pipeline reads through the row filter as its owner, and the bundle state is stored in the owner's folder |
| Pull requests get no Databricks access | `bundle validate` on every pull request | `validate` needs a login. Code that nobody has reviewed must not run next to a token |
| Approval before prod | Deploy straight after the merge | One person must decide when the shared daily quota and prod are touched |
| Actions pinned to a commit | Version tags | A tag can be moved to other code later |
| Deploy only, never run the job | Run the job after each deployment | The schedule decides when a week is loaded. A run would land an extra batch |

The first release stopped at the sign-in and changed nothing in prod. After the secrets were corrected, the second attempt deployed. The token was revoked at the end of the project, so a new release needs a new token. `scripts/deploy.py` still deploys from a laptop with OAuth.

Evidence: `p5b_checks.png`, `p5b_approval.png`, `p5b_release.png`.

## Production run

| Weeks | Loaded by | Why |
|---|---|---|
| 1 to 11 | Runs started by hand: ten landing runs, then one full job run | History. One batch is one week, so the weekly schedule would need 11 weeks to catch up |
| 12 | The schedule, 30 December at 15:15 | The unattended run that the brief asks for. It succeeded in 4 minutes 44 seconds |
| 13 | The live demonstration | A run with new data in front of the audience |

After week 11, every week in `prod` has the same rows and units as in `dev`, all 22 quality checks passed, and no sensitive column is readable without a mask.

The schedule is switched by a release started by hand (GitHub, Actions, Release to prod, Run workflow). It asks for the status and, if needed, another start time. The repository keeps the default: Monday 06:00, paused.

The Genie Agent in `prod` was asked for weeks of cover and units on hand. It answered 45.6 weeks and 2,402,326 units, the same as the fact table. Stock value by state came back empty, because the mask applies.

After the scheduled run `prod` holds 12 weeks of 5,000 stock rows, the last count is 19 December 2002 and no quality check failed. The next release paused the schedule and restored the weekly time.

Evidence: `p10_schedule_active.png`, `p10_scheduled_run.png` (launched by scheduler), `p10_prod_weeks.png`, `p10_schedule_paused.png`.

## Evidence pack

All screenshots are in `evidence/`, named by phase. The query behind each result is in `evidence/queries/`.

| Phase | Shows | Files |
|---|---|---|
| 0 | Catalog, groups, source profile, warehouse states, readable system tables, clean validate | `p0_catalog_schemas_volume.png`, `p0_groups.png`, `p0_source_profile.png`, `p0_profile_item.png`, `p0_warehouse_states.png`, `p0_system_tables.png`, `p0_bundle_validate.png` |
| 1 | Three batches in the volume, only new files per update, lineage columns, bad rows kept, table history | `p1_volume_batches.png`, `p1_pipeline_graph.png`, `p1_rows_per_update.png`, `p1_lineage_columns.png`, `p1_bad_rows_kept.png`, `p1_time_travel.png` |
| 2 | Expectations, quarantine, Bronze equals Silver plus quarantine, unique keys, SCD Type 2 | `p2_pipeline_graph.png`, `p2_expectation_metrics.png`, `p2_quarantine_reasons.png`, `p2_reconciliation.png`, `p2_unique_keys.png`, `p2_scd2_versions.png` |
| 2 | Visual data prep: canvas, parameter, generated code, output, job run | `p2_vdp_canvas.png`, `p2_vdp_parameter.png`, `p2_vdp_code.png`, `p2_vdp_output.png`, `p2_job_vdp.png` |
| 3 | Star schema, point-in-time join, metric view and its reconciliation | `p3_pipeline_graph.png`, `p3_star_schema.png`, `p3_point_in_time.png`, `p3_metric_view.png`, `p3_metric_view_reconciliation.png`, `p3_monthly_kpis.png`, `p3_job_run.png` |
| 4 | Tags, audit, unfiltered refresh, tag-driven policy. Access tests: see [Access tests](#access-tests) | `p4_governed_tags.png`, `p4_tag_assignments.png`, `p4_sensitive_audit.png`, `p4_not_silently_filtered.png`, `p4_abac_policy.png` |
| 5 | Deployment, gate, failure and repair | See [Orchestration](#orchestration) |
| 6 | Queries, KPI dashboard, restricted access | See [Serving](#serving) |
| 7 | Operations dashboard and alert | See [Operations](#operations) |
| 8 | Agent, benchmark and six tests, among them the follow-up, ambiguous, out-of-scope and sensitive questions | `p8_test_2_follow_up.png`, `p8_test_3_ambiguous.png`, `p8_test_4_out_of_scope.png`, `p8_test_5_sensitive.png`. The others: see [Genie Agent](#genie-agent) |
| 9 | Power BI report, reconciliation, restricted refresh. The report file without credentials is `src/power_bi/meridian_warehousing.pbip` | See [Power BI](#power-bi) |
| 10 | Scheduled run | See [Production run](#production-run) |

## Platform checks

- The repository is connected to the workspace as a Git folder.
- `is_account_group_member` and `is_member` both recognise groups created in workspace settings. The project uses `is_account_group_member`.
- System tables readable, with rows: `billing.usage`, `billing.list_prices`, `query.history`, `access.table_lineage` and `lakeflow` (`jobs`, `job_run_timeline`, `job_task_run_timeline`, `pipelines`, `pipeline_update_timeline`, `pipeline_events`).

### Missing or preview features

Checked against the workspace and the official documentation.

| Feature | Status | Effect on the project |
|---|---|---|
| All mandatory features of the brief | Available | None had to be replaced |
| Lakeflow Designer | The brief calls it Public Preview. The documentation page no longer shows that label (30 December 2026) | None. It is used as the brief asks |
| Account console and account-level APIs | Not on Free Edition | Groups are created in the workspace settings. CI/CD uses the owner's token instead of a service principal |
| Custom compute, R and Scala | Not on Free Edition | Everything runs serverless, in Python and SQL |

## Deviations from the brief

| Deviation | Reason |
|---|---|
| Extra catalog `meridian_t08_dev` | Two bundle targets in one Free Edition workspace need separate data |
| Bundle created in Phase 0, not Phase 5 | Every object is deployed as code from the start |
| Demo warehouse states in `dev` only | All 5 source warehouses are in Tennessee, so a state filter cannot restrict anything on the real data. `prod` keeps the real states and restricts by warehouse. `dev` assigns demo states (1 and 2 = TN, 3 and 4 = GA, 5 = KY) to prove the state level works with the same security code. One setting per target controls it. Rejected: real data only (state restriction could not be shown) and demo states everywhere (prod would hold invented values) |
| The dashboard is refreshed by the last job task, not by a schedule of its own | The job has the schedule. The dashboard then refreshes only after the quality gate has passed |
| Weeks 1 to 11 in `prod` were loaded by runs started by hand | One batch is one week, so the weekly schedule would need 11 weeks. Week 12 was loaded by the schedule |
| Saved queries are created by a notebook, not by the bundle | Bundles have no resource type for saved queries |
| The Power BI file is a text project (`.pbip`), not a `.pbix` | An imported `.pbix` holds data and the workspace address |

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
- [Unity Catalog with pipelines, refresh identity](https://docs.databricks.com/aws/en/ldp/unity-catalog)
- [Row filters and column masks](https://docs.databricks.com/aws/en/data-governance/unity-catalog/filters-and-masks/)
- [Create governed tags](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-governed-tag)
- [SET TAG](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-set-tag)
- [ABAC policies](https://docs.databricks.com/aws/en/data-governance/unity-catalog/abac/policies)
- [Repair a job run](https://docs.databricks.com/aws/en/jobs/repair-job-failures)
- [Job notifications](https://docs.databricks.com/aws/en/jobs/notifications)
- [Dynamic value references](https://docs.databricks.com/aws/en/jobs/dynamic-value-references)
- [Serverless jobs and retries](https://docs.databricks.com/aws/en/jobs/run-serverless-jobs)
- [Pipeline event log](https://docs.databricks.com/aws/en/ldp/monitor-event-logs)
- [Lakeflow Designer](https://docs.databricks.com/aws/en/designer/)
- [Lakeflow Designer parameters](https://docs.databricks.com/aws/en/designer/parameters)
- [Materialized views in Python](https://docs.databricks.com/aws/en/ldp/developer/ldp-python-ref-materialized-view)
- [Metric view window measures](https://docs.databricks.com/aws/en/uc-semantics/metric-views/advanced-techniques)
- [Metric view YAML reference](https://docs.databricks.com/aws/en/uc-semantics/metric-views/yaml-reference)
- [Table history and time travel](https://docs.databricks.com/aws/en/delta/history)
- [is_account_group_member](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_account_group_member)
- [Named parameter markers](https://docs.databricks.com/aws/en/sql/user/queries/query-parameters)
- [Dashboard parameters](https://docs.databricks.com/aws/en/dashboards/manage/filters/parameters)
- [Share a dashboard, data permissions](https://docs.databricks.com/aws/en/dashboards/share/share)
- [Dashboard task for jobs](https://docs.databricks.com/aws/en/jobs/dashboard)
- [Dashboard catalog per target](https://docs.databricks.com/aws/en/dev-tools/bundles/examples)
- [Jobs and pipelines system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs)
- [Billing system table](https://docs.databricks.com/aws/en/admin/system-tables/billing)
- [Query history system table](https://docs.databricks.com/aws/en/admin/system-tables/query-history)
- [Lineage system tables](https://docs.databricks.com/aws/en/admin/system-tables/lineage)
- [SQL alerts](https://docs.databricks.com/aws/en/sql/user/alerts)
- [Genie Agents best practices](https://docs.databricks.com/aws/en/genie-agents/best-practices)
- [Genie instructions, examples and prompt matching](https://docs.databricks.com/aws/en/genie-agents/tune-quality)
- [Genie data access](https://docs.databricks.com/aws/en/genie-agents/concepts)
- [Genie benchmarks](https://docs.databricks.com/aws/en/genie-agents/monitor)
- [Power BI Desktop with Databricks](https://docs.databricks.com/aws/en/partners/bi/power-bi-desktop)
- [Databricks connector for Power Query](https://learn.microsoft.com/en-us/power-query/connectors/databricks)
- [Metric views in Power BI](https://docs.databricks.com/aws/en/partners/bi/power-bi/publish-metric-views)
- [Power BI projects](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview)
- [Power BI report format (PBIR)](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)
- [Genie Agent definition rules](https://docs.databricks.com/aws/en/genie-agents/manage-using-api)
- [GitHub Actions for Databricks](https://docs.databricks.com/aws/en/dev-tools/ci-cd/github)
- [Workload identity federation for GitHub Actions](https://docs.databricks.com/aws/en/dev-tools/auth/provider-github)
- [GitHub deployment environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

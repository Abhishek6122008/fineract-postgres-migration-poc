# Reconciliation report

- Written: 2026-12-04 00:06:01 UTC
- Source snapshot: `out/before-cdc` (mysql, database `fineract_default`)
- Target snapshot: `out/after-cdc` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 333 compared, 0 differences
OK   loan balances: 385 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before-cdc/summary.json` 5e84ca500439c352727ee26ca0e92ce4060867ba5e1cffa58ef45e6a33554cad
- `out/before-cdc/row_counts.tsv` a3aeb45d23820d8dbccf1f222fbc3db9e0b4a357f41655d892fab3e54a2d05f1
- `out/before-cdc/decimal_sums.tsv` dc9002feb4c9b8c26a533fc16c80a858596441d8942fb85acd41e788b64cfc69
- `out/before-cdc/date_sums.tsv` 6af99852679ef915b5fb677f504edfbde6fd549ce3c948e806966944561c98fc
- `out/before-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/before-cdc/content_sums.tsv` 8eaa5d2f703106a2a99ad89033c0dd64a96aeeadb99fe256cd04298aa40246db
- `out/before-cdc/trial_balance.tsv` 21bf02e02b7fa0d74f27605bfb3c4bd60b343300fd14bfd20cc5ecc181ce039c
- `out/before-cdc/loans.tsv` 99f91147479a1297b9ebf43da828dc658f3eeb0010c48c8d3885021be6b7cdd9
- `out/before-cdc/savings.tsv` bf821bb90d2cea38d8101bdb0aaaa76917502eb4c00d533e65d9bd12aa1f0ccd
- `out/after-cdc/summary.json` 1c7c27211d62131271011cc16772939318c005ca386cda4bea998ab1a7e8c5cf
- `out/after-cdc/row_counts.tsv` 50e2531d5eb72a6bb26e2a30e8066d41787ecc0ede65b0a8ca74fc3f6676abed
- `out/after-cdc/decimal_sums.tsv` dc9002feb4c9b8c26a533fc16c80a858596441d8942fb85acd41e788b64cfc69
- `out/after-cdc/date_sums.tsv` 0194c0307044c52db58b1f16f724c7c48af3970a4011ffbe5f4f7a823eeaa93a
- `out/after-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/after-cdc/content_sums.tsv` 7a455cafdb5512b5804e012cbacd1aaffa166f4c6432ca0fdbcaaccb8c72cc81
- `out/after-cdc/trial_balance.tsv` 7690e7641314eebf9e767ad4fb782294454aeb10147484a67242aab47932b6e7
- `out/after-cdc/loans.tsv` ce1a269223e78745fb456cd23818b3d4ad807197375cf7fa0d8d5eef307aa2d6
- `out/after-cdc/savings.tsv` c5616068833b143daac4f15517b7208aa48ac8c67ad0b1dac94b595ce2e33359

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

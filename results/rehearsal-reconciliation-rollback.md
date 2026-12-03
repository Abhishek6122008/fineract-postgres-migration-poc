# Reconciliation report

- Written: 2026-12-03 23:09:20 UTC
- Source snapshot: `out/rollback/source` (postgres, database `fineract_default`)
- Target snapshot: `out/rollback/target` (mariadb, database `fineract_default_rollback`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1740 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/rollback/source/summary.json` bc0412d6d7107f172b6984549c3a90c9240194f62edd859250789c743fffa9cb
- `out/rollback/source/row_counts.tsv` 236a31af36cc7edd89260b62235bf97a5be7ab12fe86afe6d4159da90c59d8bc
- `out/rollback/source/decimal_sums.tsv` fc70572eaa120c61af461305d2d1fe9baa897e70f1e7747ee28fd9d440472509
- `out/rollback/source/date_sums.tsv` afaa8871a0216249f6bc37233c1efb24a768c352ca63fa641615714c3f46959a
- `out/rollback/source/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/rollback/source/content_sums.tsv` 5a73a748c4f7163cbbf4d385113c7bd3e34f6a084fb777a4a8d4b8ffed4b2309
- `out/rollback/source/trial_balance.tsv` 9f13f046a6967a0eb3a417d11a0a33ae360b62e44b49a9722f15cc1e542dcdc1
- `out/rollback/source/loans.tsv` 4461e579552f998353110983703723c5d0bd0aecbc621ba8baa78bb8f51e6554
- `out/rollback/source/savings.tsv` a8f82e39599e95865cbbc6f9d0b4449c554946fc1dd81b112d68804c07b60615
- `out/rollback/target/summary.json` 54c92c53d81f999993d2900c6ae56d06c3c360fcc59fb90dd2eece347228d630
- `out/rollback/target/row_counts.tsv` 84ea95518e47946898755dc34778b38b746f9e152ff72bd6697d8fd358f6b9c9
- `out/rollback/target/decimal_sums.tsv` fc70572eaa120c61af461305d2d1fe9baa897e70f1e7747ee28fd9d440472509
- `out/rollback/target/date_sums.tsv` ee6581de45b05cf2cac6dc53d06c4be6ba0582717e57d4a84a81c8540b34dbc7
- `out/rollback/target/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/rollback/target/content_sums.tsv` d1553d24d7eb84f57babf6370e2368999f45dd8badd62bc5e1571a227694c252
- `out/rollback/target/trial_balance.tsv` d7aeefe7a59290d00d6f9bde0d761d639bb084e2e96e6a172250851b037a040c
- `out/rollback/target/loans.tsv` 8361e65888d7d6d3d3918acc52ae5b594e95b559ac05ec5e6ebaddf7e2cb3d64
- `out/rollback/target/savings.tsv` 4adb96cdb665cb48aef53d6bb8e062be0ab70c149f028485b70d559aaaf23af0

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

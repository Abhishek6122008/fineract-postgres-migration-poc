# Reconciliation report

- Written: 2026-12-03 22:27:38 UTC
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
OK   loan balances: 1431 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/rollback/source/summary.json` af7d72560a5c97de1517226cd67402bf876e0176a75230deb282521b1e9c326a
- `out/rollback/source/row_counts.tsv` d0beb5c23a0792e77111ddf907a85e59a0dc258213055982bd263e45085a3279
- `out/rollback/source/decimal_sums.tsv` a1d02a881a1ae2f4054c3e778137415a7c988a1ee6756bcfe72460757661de88
- `out/rollback/source/date_sums.tsv` da5db970716102051238b0908184d5679fc0f101697c155becba404b22833cca
- `out/rollback/source/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/rollback/source/content_sums.tsv` 5272da9b099c3a86063184b32bd272f9d1609989adf19810520967bb85145e3c
- `out/rollback/source/trial_balance.tsv` 89ecde17a9b4e7b48140fa5ad86b0c96ddce855f597aa205f617f7861d29b132
- `out/rollback/source/loans.tsv` 37341a3a7f15e5b76de11bd1f9470d94db4d47e3b1af8f66ed6b053a1cb8cb4b
- `out/rollback/source/savings.tsv` 814ae2c9a926bbf86ba530f343fe3114269c5e008c2b9b6c3f23f5b865b1b03f
- `out/rollback/target/summary.json` bf53e6aa1d0a35f90ee177167dd4d1a4d15287fb99de948e365fb9b13bdcc857
- `out/rollback/target/row_counts.tsv` e1420932c90bedbef7f0c2aa55544c8082ef50bbb9b435e80fa586ece5fa1e73
- `out/rollback/target/decimal_sums.tsv` a1d02a881a1ae2f4054c3e778137415a7c988a1ee6756bcfe72460757661de88
- `out/rollback/target/date_sums.tsv` 6da8a1ada60b8f26ec7d8a39011fe8f149fe9e176303f81a63732abd15ba7672
- `out/rollback/target/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/rollback/target/content_sums.tsv` 53789252ff387a66b650de91927ec10f14a4ef61c8c38d842fd3524bae7db54c
- `out/rollback/target/trial_balance.tsv` 3f923ad90301096e9db73dcf791036a7caee6ed357aa06d853aa1ba3046aa9f0
- `out/rollback/target/loans.tsv` f08b435fd44693a32ea46ad45e206f682c701401acb5fdc6cda14a3d205b2060
- `out/rollback/target/savings.tsv` 7d7351bbf5bdccdf171ce843222790d8cc07f1bfb05c2a18565e25a4e8e593d8

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

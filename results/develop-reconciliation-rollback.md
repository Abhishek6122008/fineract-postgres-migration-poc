# Reconciliation report

- Written: 2026-12-06 00:09:19 UTC
- Source snapshot: `out/rollback/source` (postgres, database `fineract_default`)
- Target snapshot: `out/rollback/target` (mariadb, database `fineract_default_rollback`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 286 compared, 0 differences
OK   sum of every decimal column: 377 compared, 0 differences
OK   every date/time column (count, sum in UTC): 497 compared, 0 differences
OK   every TIME column (count, sum): 3 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2196 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1810 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/rollback/source/summary.json` 807a96b4c82eff7cd68f0e79a77c6ab0a81ff02ff98b3605d3e09559d2d32a54
- `out/rollback/source/row_counts.tsv` 95f5c9d5e1b32b825bb834973ed332f11e01f94b0aa3479bf2a1656ae03d8571
- `out/rollback/source/decimal_sums.tsv` d93e1fed4dae6b107e90b40797a1fa649159e484eceff95165d1aa30fa6f84df
- `out/rollback/source/date_sums.tsv` ae4ad3ca1168540eb1e516d82a17af43d5b85fcda8d481d059e2f30954134ea8
- `out/rollback/source/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/rollback/source/content_sums.tsv` d4a22fe5b521dca5bc05b0181af05bc65ae22f8a8d38628380e5ea4387e7da8b
- `out/rollback/source/trial_balance.tsv` 78f2d078ad8f18979bd5d874882603c2e158c66a177afb4fde6feacf9cd5f503
- `out/rollback/source/loans.tsv` 8607275e07dd98762f1c6a8691d85b39267716c9c8cc954f1be324c1bc2436c0
- `out/rollback/source/savings.tsv` 607622d084cbccd967d2187b21c2ae2c72d05b832ddab0dfe8e0764e4e1f1b47
- `out/rollback/target/summary.json` 3c216afaf2c166fb3e8b5658e4295df604281343496b6ca676d4d187dd35c8a9
- `out/rollback/target/row_counts.tsv` c956d69a2c0f2032dfe68dd2c36f102e69c5ad943a7729d563badb07ebde6581
- `out/rollback/target/decimal_sums.tsv` d93e1fed4dae6b107e90b40797a1fa649159e484eceff95165d1aa30fa6f84df
- `out/rollback/target/date_sums.tsv` 368309a232ef7fd043da35657cd7cb5eda8e716c941418f67649c3c37359e43c
- `out/rollback/target/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/rollback/target/content_sums.tsv` aba461021956c885a66f2261768c5463fd750c190702f52dedd561cc62ad704e
- `out/rollback/target/trial_balance.tsv` d284bce5c4760af2a5728830727fa2dfdee087da6305f6f7b5b5837d3b9d677b
- `out/rollback/target/loans.tsv` b094b4bec7217282ce367ab41d52d3aa9f9da0424d1beda0976a7b6698d47ca1
- `out/rollback/target/savings.tsv` 9aa9aba539c77917a9ddfa75315ded32fc72cc278b89b841725ebf6e2548c45a

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

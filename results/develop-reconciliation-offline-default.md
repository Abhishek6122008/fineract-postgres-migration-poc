# Reconciliation report

- Written: 2026-12-05 23:46:58 UTC
- Source snapshot: `out/before` (mariadb, database `fineract_default`)
- Target snapshot: `out/after` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 286 compared, 0 differences
OK   sum of every decimal column: 377 compared, 0 differences
OK   every date/time column (count, sum in UTC): 497 compared, 0 differences
OK   every TIME column (count, sum): 3 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2196 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1739 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before/summary.json` fe8b05011321b5a205f2e018da35f4c4c9276059fd039d4ce40e4d1b7d050360
- `out/before/row_counts.tsv` c58b9bfa2694facacf05767475ea078b89889143223e06936cd35c2773fb25ec
- `out/before/decimal_sums.tsv` 774cf93ebf0c65a176c7d8e30dc1fb8a0e5128fd9f55851c613d6698ec60efa2
- `out/before/date_sums.tsv` 28efe9227ab217ee55ec80232f6e1da17b9bd7684d0812d5710686c67872f0b8
- `out/before/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/before/content_sums.tsv` 7392ecb3ad8a7d1ada2e733819876ac91c29c08bc50c056bc5bed90333dce343
- `out/before/trial_balance.tsv` 567ad8d67758562c9c8ce108307d41d4bf93fbf9fabab1c8493370b22af99913
- `out/before/loans.tsv` 5734a18a21f33709d04f0a32dda4bc7da562c762a1c2cf73b1a948bb2903eef1
- `out/before/savings.tsv` 6a3528a4883470e1328d097509c304b89ee8254ed1698793ce9c02f42ad3b0a9
- `out/after/summary.json` 711d034b69c31ea7f25d75bf589e704afc24de5739adf982785ec0164aeb2507
- `out/after/row_counts.tsv` 42bed95d5c5372f98a045028df4b329b62833b1b2ca14c20917de144a3a675a2
- `out/after/decimal_sums.tsv` 774cf93ebf0c65a176c7d8e30dc1fb8a0e5128fd9f55851c613d6698ec60efa2
- `out/after/date_sums.tsv` 9c11bf9592de4764118d472b8f3ddfb5c2cc8f8b02ed56d985d110b0924f01d4
- `out/after/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/after/content_sums.tsv` c2db2eb7557ecc106974e72f639ea4282e3f5abca286ad224a5e3f02981d5eba
- `out/after/trial_balance.tsv` 29cfa113aab5771f7b30676fdf625bec93d0697c5bfc4c4efe476e9a91bfa435
- `out/after/loans.tsv` 9c4629c3fef4856e72dc27970231d06bf4731b690074790be8a11182abe6836a
- `out/after/savings.tsv` 2cfc52e2d90a1bba755b26157d7c2623b4f52d52fd40da36876b429f26ee103e

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

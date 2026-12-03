# Reconciliation report

- Written: 2026-12-03 21:42:56 UTC
- Source snapshot: `out/batch-src-tenants` (mariadb, database `fineract_tenants`)
- Target snapshot: `out/batch-dst-tenants` (postgres, database `fineract_tenants`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 4 compared, 0 differences
OK   sum of every decimal column: 0 compared, 0 differences
OK   every date/time column (count, sum in UTC): 5 compared, 0 differences
OK   every TIME column (count, sum): 0 compared, 0 differences
OK   every other column (count, sum or checksum by id): 38 compared, 0 differences
OK   tenants (name, time zone, country, joined): 1 compared, 0 differences
OK   tenant connection pool settings: 1 compared, 0 differences
OK   OIDC settings per tenant: 0 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/batch-src-tenants/summary.json` 5253885cbb82930d9a37262f6f2a90f66d7b96f691d51de32003a6d152d4ff1a
- `out/batch-src-tenants/row_counts.tsv` 42af933ed0d61d49c6be2515c85f5beb332ff741674075e21a01f9da22481e46
- `out/batch-src-tenants/decimal_sums.tsv` b58a2a4e811eb9de5920dda907fe16ddecbd2e5e336fa51e43ce04e2bf304c11
- `out/batch-src-tenants/date_sums.tsv` f719e8a90ce3ebee3a70c56eed482686805498fd8fcef3cb5ea20f545029625a
- `out/batch-src-tenants/time_sums.tsv` 34d3f9167efe56c2e427c761138e8f1c3beeb401e794fa242bff638300e1f4e3
- `out/batch-src-tenants/content_sums.tsv` 2f8987390b29009cf7153cf89e068762f2ce9874a380fcfc515e59c0b9f8a57e
- `out/batch-src-tenants/tenants.tsv` c7c258fa201b9571801616d160b8954af46a6427faed95308ce2d9b500558998
- `out/batch-src-tenants/tenant_connections.tsv` cf78b1b1bdb5b7a1bcf7b4040dc5ae1ea532fd7ebaf16c0b6776792b0ba368ac
- `out/batch-src-tenants/oidc.tsv` 4e3d93e4be51cb1b356f290a6125a1c2a06f80d1581ac04d0b92ddff81badbb5
- `out/batch-dst-tenants/summary.json` c3a715a1c9eb12a3dfd1c8cce68732e2c16ace61567653ce0571ef98dd8e6e88
- `out/batch-dst-tenants/row_counts.tsv` 42af933ed0d61d49c6be2515c85f5beb332ff741674075e21a01f9da22481e46
- `out/batch-dst-tenants/decimal_sums.tsv` b58a2a4e811eb9de5920dda907fe16ddecbd2e5e336fa51e43ce04e2bf304c11
- `out/batch-dst-tenants/date_sums.tsv` 7709a3bc9af90af9ad15ba3b9b1e0351c0cb008e4394dad9db1bcead3ea986dc
- `out/batch-dst-tenants/time_sums.tsv` 34d3f9167efe56c2e427c761138e8f1c3beeb401e794fa242bff638300e1f4e3
- `out/batch-dst-tenants/content_sums.tsv` 6de3d26e4d3b7e4d1c7929237f2be59f24cdcd9afa4b252cc32006aa90bf1fc2
- `out/batch-dst-tenants/tenants.tsv` c7c258fa201b9571801616d160b8954af46a6427faed95308ce2d9b500558998
- `out/batch-dst-tenants/tenant_connections.tsv` cf78b1b1bdb5b7a1bcf7b4040dc5ae1ea532fd7ebaf16c0b6776792b0ba368ac
- `out/batch-dst-tenants/oidc.tsv` 4e3d93e4be51cb1b356f290a6125a1c2a06f80d1581ac04d0b92ddff81badbb5

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

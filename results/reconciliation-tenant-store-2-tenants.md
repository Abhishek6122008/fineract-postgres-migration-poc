# Reconciliation report

- Written: 2026-12-03 22:08:25 UTC
- Source snapshot: `out/before-tenants` (mariadb, database `fineract_tenants`)
- Target snapshot: `out/after-tenants` (postgres, database `fineract_tenants`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 4 compared, 0 differences
OK   sum of every decimal column: 0 compared, 0 differences
OK   every date/time column (count, sum in UTC): 5 compared, 0 differences
OK   every TIME column (count, sum): 0 compared, 0 differences
OK   every other column (count, sum or checksum by id): 38 compared, 0 differences
OK   tenants (name, time zone, country, joined): 2 compared, 0 differences
OK   tenant connection pool settings: 2 compared, 0 differences
OK   OIDC settings per tenant: 0 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before-tenants/summary.json` e56cbc7988cb59e34a796768159985112b2ba49da324203738549e8e21135ceb
- `out/before-tenants/row_counts.tsv` ac2707c18016338f8db7abdcd1d482b6c346244b2e336a7674e19caa04f694a5
- `out/before-tenants/decimal_sums.tsv` b58a2a4e811eb9de5920dda907fe16ddecbd2e5e336fa51e43ce04e2bf304c11
- `out/before-tenants/date_sums.tsv` e2ea9c5bd48a353eab212a8c1d162ebb0aef85099614777af90ec46e9447725a
- `out/before-tenants/time_sums.tsv` 34d3f9167efe56c2e427c761138e8f1c3beeb401e794fa242bff638300e1f4e3
- `out/before-tenants/content_sums.tsv` e35e62c9ee2f60d375a21ed48711006e01b3c13c28d2931c37b9256e47ee33ba
- `out/before-tenants/tenants.tsv` df37ceefd40df03d55bb3040e29e8509b834c5ca1c2e3118e368126533f9d16e
- `out/before-tenants/tenant_connections.tsv` bb3c8477c352e73d630453cbeff6e24da6b4b6011350b41421569678dc44fb0c
- `out/before-tenants/oidc.tsv` 4e3d93e4be51cb1b356f290a6125a1c2a06f80d1581ac04d0b92ddff81badbb5
- `out/after-tenants/summary.json` eba2ac13b3b7e5824890c3daf0ccb09ce741eb057963454ec513486bbd0426db
- `out/after-tenants/row_counts.tsv` ac2707c18016338f8db7abdcd1d482b6c346244b2e336a7674e19caa04f694a5
- `out/after-tenants/decimal_sums.tsv` b58a2a4e811eb9de5920dda907fe16ddecbd2e5e336fa51e43ce04e2bf304c11
- `out/after-tenants/date_sums.tsv` cd14d1c8db2764d2ce4c6682197a046afb370b4f3f82f0be560425984fda180c
- `out/after-tenants/time_sums.tsv` 34d3f9167efe56c2e427c761138e8f1c3beeb401e794fa242bff638300e1f4e3
- `out/after-tenants/content_sums.tsv` 66e16aac32bec35e8bf6228ed133dad1d286250bb80010620da5d24b691e82c7
- `out/after-tenants/tenants.tsv` df37ceefd40df03d55bb3040e29e8509b834c5ca1c2e3118e368126533f9d16e
- `out/after-tenants/tenant_connections.tsv` bb3c8477c352e73d630453cbeff6e24da6b4b6011350b41421569678dc44fb0c
- `out/after-tenants/oidc.tsv` 4e3d93e4be51cb1b356f290a6125a1c2a06f80d1581ac04d0b92ddff81badbb5

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

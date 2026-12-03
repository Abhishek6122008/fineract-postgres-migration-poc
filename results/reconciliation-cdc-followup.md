# Reconciliation report

- Written: 2026-12-03 22:06:00 UTC
- Source snapshot: `out/cdc3-src` (mariadb, database `fineract_default`)
- Target snapshot: `out/cdc3-dst` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1430 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/cdc3-src/summary.json` 5e9af3ba096a7fc536181db31cf3e6492bb403e196ef8abe5a689db6e4c85e9b
- `out/cdc3-src/row_counts.tsv` 54305e11e250c5cad1517cba37da94b3c25c954a815ec71f9bb960c5c5b3be5f
- `out/cdc3-src/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/cdc3-src/date_sums.tsv` 46b2111377ee793e7f028f5dcabe7a5c58c5a272aa8a76c2c5c1be264bb7d55e
- `out/cdc3-src/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/cdc3-src/content_sums.tsv` 1fa13f2d2e2a1909bc2b210f48e552ee57f2d6f5b010df898309017585e57cf5
- `out/cdc3-src/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/cdc3-src/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/cdc3-src/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/cdc3-dst/summary.json` 74251801213f1db3fb946f8a2fd2ff6419893da4e09b767302a0fc1890278abb
- `out/cdc3-dst/row_counts.tsv` 03a92acdea09b750b8a9293874d614d8a78235e3b4d5856f040839b176190e84
- `out/cdc3-dst/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/cdc3-dst/date_sums.tsv` 3f78b1007d7f918693bfe29c45533013ad09526ad424f93ebc80840ded9aef54
- `out/cdc3-dst/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/cdc3-dst/content_sums.tsv` ef5b1faa5fc438b042b246379b916c86f53ead2af55f549118f7ea4b8a2cf69c
- `out/cdc3-dst/trial_balance.tsv` db82eef8e1076f09f61756698c8c4cc7b2e4fa2407f30c0bac26c869761204d1
- `out/cdc3-dst/loans.tsv` 23b0509ea37243b041860651568461fc61c2e339b1aee474ba464601da2dd294
- `out/cdc3-dst/savings.tsv` 05c0af005e6de07dae5a1262e83b66a9626c7d05db29b5d8de7ef63f6b827f49

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

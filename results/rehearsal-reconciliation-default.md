# Reconciliation report

- Written: 2026-12-03 22:43:48 UTC
- Source snapshot: `out/before` (mariadb, database `fineract_default`)
- Target snapshot: `out/after` (postgres, database `fineract_default`)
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

- `out/before/summary.json` ca0f74f5a81e1bf4b1e3758906274abad70c592228b9ef54854aaa337b253056
- `out/before/row_counts.tsv` 54305e11e250c5cad1517cba37da94b3c25c954a815ec71f9bb960c5c5b3be5f
- `out/before/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/before/date_sums.tsv` 46b2111377ee793e7f028f5dcabe7a5c58c5a272aa8a76c2c5c1be264bb7d55e
- `out/before/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/before/content_sums.tsv` 10f2366750b0a3346d8e7c2d2ca71ddd2080c26a718a25169a30ac35b5343fe3
- `out/before/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/before/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/before/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/after/summary.json` 8fb7337a2e212782ead81296fc2156cf2ea5ee71968946e2d9a1037ea9df7bc1
- `out/after/row_counts.tsv` 03a92acdea09b750b8a9293874d614d8a78235e3b4d5856f040839b176190e84
- `out/after/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/after/date_sums.tsv` 76284a39bb258d19a85590829e7600858fb1af4210f015d390f9833cc736801d
- `out/after/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/after/content_sums.tsv` 1ac28c08da4b59ae0372da57f91c104772b6a21a56ee880b47600a636147c449
- `out/after/trial_balance.tsv` db82eef8e1076f09f61756698c8c4cc7b2e4fa2407f30c0bac26c869761204d1
- `out/after/loans.tsv` 23b0509ea37243b041860651568461fc61c2e339b1aee474ba464601da2dd294
- `out/after/savings.tsv` 05c0af005e6de07dae5a1262e83b66a9626c7d05db29b5d8de7ef63f6b827f49

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

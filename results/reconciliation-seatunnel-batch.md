# Reconciliation report

- Written: 2026-12-03 21:42:56 UTC
- Source snapshot: `out/batch-src` (mariadb, database `fineract_default`)
- Target snapshot: `out/batch-dst` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1272 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/batch-src/summary.json` 0b81692fe147a4af9185891eb4634e8b3330abefb25ce503929ebb12bbdac21d
- `out/batch-src/row_counts.tsv` 0549f9378d5b662c02032a85409a74da9753fecb88df9e39510cd598b8551504
- `out/batch-src/decimal_sums.tsv` 43151d6dce9b6f085f5437e5f0e28d21f2298faa4afa4245638bcbe94c2f1250
- `out/batch-src/date_sums.tsv` 28af467414ec22cc12f7042e9d2c107c39d1c9ffbb9b734fab085bff3dddae12
- `out/batch-src/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/batch-src/content_sums.tsv` 1f750e26497193dd0316d9d49f25eafb77aa9e1ddcdf8fbc5cc799773a5c6d61
- `out/batch-src/trial_balance.tsv` f60f19af6fa57a6a3d996808a54aee733ed3921754eab5413722db8c05078f9a
- `out/batch-src/loans.tsv` c78e6f6beee568e1d55496b5009278c958a81981adf30e902f165366ce75409b
- `out/batch-src/savings.tsv` 5b8f6fbfe75582dca19f755c9a66dcc4badc8dcb9537b02f5af5853849b292ad
- `out/batch-dst/summary.json` fe4b551cf5d35d2ee75f2f9be68aecc9344c8481e50b0764c5d71a79ccfc2dff
- `out/batch-dst/row_counts.tsv` 8c06f31ccef2f142ef0b220e623749b9e7afd75e4924f97ebbc0a7e17539a97f
- `out/batch-dst/decimal_sums.tsv` 43151d6dce9b6f085f5437e5f0e28d21f2298faa4afa4245638bcbe94c2f1250
- `out/batch-dst/date_sums.tsv` 69c855a8209c7bf91db887e23e876423f798fbf948220c79ce6f0c17ab082565
- `out/batch-dst/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/batch-dst/content_sums.tsv` 6196147529a0345382cdb200846fb8652e42bf3aa4ef8485307f76966be4327a
- `out/batch-dst/trial_balance.tsv` 50d08678409c9e6decd0b604c7f3a2d1037e83650fea841e4ea90afe33b72525
- `out/batch-dst/loans.tsv` a64c610535a443596f4165dc3a050d563216ff47c45a0ae19720c308ba418416
- `out/batch-dst/savings.tsv` 434b4808688ac651afe8e0475a97e39cfc52ac105cb2503775ac18ea1514d54f

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

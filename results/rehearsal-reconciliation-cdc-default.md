# Reconciliation report

- Written: 2026-12-03 23:06:13 UTC
- Source snapshot: `out/before-cdc` (mariadb, database `fineract_default`)
- Target snapshot: `out/after-cdc` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1739 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before-cdc/summary.json` 6bc110a146eaa9ba819b975e93c9ec44c75373c325cd7174ee5861cfe43194ec
- `out/before-cdc/row_counts.tsv` d7bbb8aec613010ed8861945a71df3177e18e8a693d546421a13beda3e54d8fd
- `out/before-cdc/decimal_sums.tsv` be6128f7ce60398255217b3944122ae69010702939c1fbd22bb35bc2d1160445
- `out/before-cdc/date_sums.tsv` a216123408e7772a420c7c3bbe372e7fddd77acda82f8d2371a36f478496b41b
- `out/before-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/before-cdc/content_sums.tsv` 574c7ded8eb08d1b270e28e050b491e48139d78c56a9653ea1868439709510ad
- `out/before-cdc/trial_balance.tsv` 567ad8d67758562c9c8ce108307d41d4bf93fbf9fabab1c8493370b22af99913
- `out/before-cdc/loans.tsv` 5734a18a21f33709d04f0a32dda4bc7da562c762a1c2cf73b1a948bb2903eef1
- `out/before-cdc/savings.tsv` 6a3528a4883470e1328d097509c304b89ee8254ed1698793ce9c02f42ad3b0a9
- `out/after-cdc/summary.json` 8038795a3decba59feedbaea56853e684049a0852bbf04d8d9d25734d0bdb9f6
- `out/after-cdc/row_counts.tsv` 91183739898b61302c085434b1e184f1b608baee1cbd99e9c3b363ac84793773
- `out/after-cdc/decimal_sums.tsv` be6128f7ce60398255217b3944122ae69010702939c1fbd22bb35bc2d1160445
- `out/after-cdc/date_sums.tsv` 87b1296d4205a8d0daa64e42bf9df4ede01871e5d845a5b635c5d5a0906d3449
- `out/after-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/after-cdc/content_sums.tsv` c39d4d89f3f69f0fe27f61adb8d9cb3c3c8fba1912db289fca295fa46dc02d5f
- `out/after-cdc/trial_balance.tsv` 29cfa113aab5771f7b30676fdf625bec93d0697c5bfc4c4efe476e9a91bfa435
- `out/after-cdc/loans.tsv` 9c4629c3fef4856e72dc27970231d06bf4731b690074790be8a11182abe6836a
- `out/after-cdc/savings.tsv` 2cfc52e2d90a1bba755b26157d7c2623b4f52d52fd40da36876b429f26ee103e

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

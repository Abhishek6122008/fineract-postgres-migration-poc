# Reconciliation report

- Written: 2026-12-06 00:04:20 UTC
- Source snapshot: `out/before-cdc` (mariadb, database `fineract_default`)
- Target snapshot: `out/after-cdc` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 286 compared, 0 differences
OK   sum of every decimal column: 377 compared, 0 differences
OK   every date/time column (count, sum in UTC): 497 compared, 0 differences
OK   every TIME column (count, sum): 3 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2196 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1809 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before-cdc/summary.json` 322259b54da0c609b506fbc97792e34ceefbbc08e3c9681fa62aba83f94deb14
- `out/before-cdc/row_counts.tsv` ceb672da707b4747efbd6d6875d40129efce921a819a69d20bbe2b0ff04be72b
- `out/before-cdc/decimal_sums.tsv` 82ee1a6dd3257888a304f1bceb582f0bd5a864fc298f75998416a439880f5b7b
- `out/before-cdc/date_sums.tsv` 858716a6fe0c6fcd95cb71ff3471d1e5186e01aa10556c801ff4de56a9b27514
- `out/before-cdc/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/before-cdc/content_sums.tsv` dcbc2fba38e26c9af3707e4518daf0a0c324d349d4595311b078fc3d13323c96
- `out/before-cdc/trial_balance.tsv` 7a15cca2ced6cedba15e92616eccaf2ffafe4644f28200fa755e3009a7482443
- `out/before-cdc/loans.tsv` b10ca7738d6bb1e4e59f7c63796d63fedd6a1a72b6c119560612c98fdbcc18c0
- `out/before-cdc/savings.tsv` b6e7438f8407837dddde231c55558fbc844f24bc83be7c7e4e7a1be43be0e0d4
- `out/after-cdc/summary.json` 7f5e368a7654be5f8e18fbac6aa8b382d62e572c0dbe98ba3f1cb9157e4ce5ae
- `out/after-cdc/row_counts.tsv` c32249dcc85a5e93eb55c4bf019bae85ad2b977673db32868a11d7b3d5a3c28f
- `out/after-cdc/decimal_sums.tsv` 82ee1a6dd3257888a304f1bceb582f0bd5a864fc298f75998416a439880f5b7b
- `out/after-cdc/date_sums.tsv` 8928bd4201ea4f6093badb688d922e2d0fb48e07509dd2002cc8676b94f024a1
- `out/after-cdc/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/after-cdc/content_sums.tsv` 71b15486f10efe2ad0c7ad57a06806a5c504873a48c347b8bac531430864e116
- `out/after-cdc/trial_balance.tsv` e78729fe014f15defec65808125cdbb3f1471a260e8140b38dd45f410d95181d
- `out/after-cdc/loans.tsv` 7895c8d0578d90dc6f1f03bc3edc6eb79695a18e0021e90048d053ae58f0af71
- `out/after-cdc/savings.tsv` e2b3ee991ce10a8b2a05cd53017fc82d8913d948212ba44ba202c781785f1d55

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

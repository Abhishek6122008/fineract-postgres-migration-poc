# Reconciliation report

- Written: 2026-12-03 23:06:18 UTC
- Source snapshot: `out/fineract_t2/before-cdc` (mariadb, database `fineract_t2`)
- Target snapshot: `out/fineract_t2/after-cdc` (postgres, database `fineract_t2`)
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

- `out/fineract_t2/before-cdc/summary.json` f7f143f170e251fc1c77ab7543e2d95c922996b7039babec345390533a24291c
- `out/fineract_t2/before-cdc/row_counts.tsv` 16c197fea1aff6366e86eac4da5bb336227484af5a10e648629b647924fa987f
- `out/fineract_t2/before-cdc/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/fineract_t2/before-cdc/date_sums.tsv` c322c225e8978e56535c77f9a91bf0930f6ac1be6916ec0d6d3c788a7e508981
- `out/fineract_t2/before-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/fineract_t2/before-cdc/content_sums.tsv` ad2a4143cec884a9da7f19a48692530ed8e3d10fc91723b59a5476d8d7f003b1
- `out/fineract_t2/before-cdc/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/fineract_t2/before-cdc/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/fineract_t2/before-cdc/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/fineract_t2/after-cdc/summary.json` c6d558188568ac5a91116ce86ddc1d2fed652f6d6cb78434ce5b42f187509b74
- `out/fineract_t2/after-cdc/row_counts.tsv` 15c514e2019fb1b3278bd5e2a2768b91e745c5a7b5bcda4b185573ac38dd478f
- `out/fineract_t2/after-cdc/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/fineract_t2/after-cdc/date_sums.tsv` 8001c9b24e1987cb2c84850796942480b0e1b7bfda257fcc6416a3bc45ea3791
- `out/fineract_t2/after-cdc/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/fineract_t2/after-cdc/content_sums.tsv` 4a5b3a9f069c6c36ad4f5d9f9291b36f7708f5c4332a26b65d568a23cd885fa4
- `out/fineract_t2/after-cdc/trial_balance.tsv` db82eef8e1076f09f61756698c8c4cc7b2e4fa2407f30c0bac26c869761204d1
- `out/fineract_t2/after-cdc/loans.tsv` 23b0509ea37243b041860651568461fc61c2e339b1aee474ba464601da2dd294
- `out/fineract_t2/after-cdc/savings.tsv` 05c0af005e6de07dae5a1262e83b66a9626c7d05db29b5d8de7ef63f6b827f49

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

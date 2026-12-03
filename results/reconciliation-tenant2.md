# Reconciliation report

- Written: 2026-12-03 22:08:23 UTC
- Source snapshot: `out/fineract_t2/before` (mariadb, database `fineract_t2`)
- Target snapshot: `out/fineract_t2/after` (postgres, database `fineract_t2`)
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

- `out/fineract_t2/before/summary.json` 687c51590b49d43ca4cbf068605fd2477065bae29afef4706ef9e8b69d348a2b
- `out/fineract_t2/before/row_counts.tsv` d45e139293903d313705744b8e1010f4e0890f2ee3ba807a3212f8c02747c4ca
- `out/fineract_t2/before/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/fineract_t2/before/date_sums.tsv` 1accfa2d12af3166135e7c56e87876ed21e30fbdc443b1558dae08d205d24d2b
- `out/fineract_t2/before/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/fineract_t2/before/content_sums.tsv` 8d21e7acde8e65e7b10ac70624a40b2ce86cdecaf484c266af93a225e3f1fd69
- `out/fineract_t2/before/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/fineract_t2/before/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/fineract_t2/before/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/fineract_t2/after/summary.json` 2591bd9cceda453088a00cf8f4b20dc5b936cc9765382eb0497444c05614472b
- `out/fineract_t2/after/row_counts.tsv` 9138631313c7a4cffcb6e1bfeae91de37f92df203ffcfda1de240c98f20145a5
- `out/fineract_t2/after/decimal_sums.tsv` 023767dfa8e135af80315b5be0aa3c7b78bf631d11b8d126bb1642d0f02ef1f6
- `out/fineract_t2/after/date_sums.tsv` a76c8a9c42b98c80aa5f696934fc16d1732667fe655a2ac393f4b5a61e211ff5
- `out/fineract_t2/after/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/fineract_t2/after/content_sums.tsv` 4ed02e7dfceb2fe11dce8a73cda80489a24718853bec2f3c350b3c2a114d6c35
- `out/fineract_t2/after/trial_balance.tsv` db82eef8e1076f09f61756698c8c4cc7b2e4fa2407f30c0bac26c869761204d1
- `out/fineract_t2/after/loans.tsv` 23b0509ea37243b041860651568461fc61c2e339b1aee474ba464601da2dd294
- `out/fineract_t2/after/savings.tsv` 05c0af005e6de07dae5a1262e83b66a9626c7d05db29b5d8de7ef63f6b827f49

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

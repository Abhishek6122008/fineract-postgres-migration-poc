# Reconciliation report

- Written: 2026-12-06 00:04:45 UTC
- Source snapshot: `out/fineract_t2/before-cdc` (mariadb, database `fineract_t2`)
- Target snapshot: `out/fineract_t2/after-cdc` (postgres, database `fineract_t2`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 286 compared, 0 differences
OK   sum of every decimal column: 377 compared, 0 differences
OK   every date/time column (count, sum in UTC): 497 compared, 0 differences
OK   every TIME column (count, sum): 3 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2196 compared, 0 differences
OK   trial balance per GL account: 326 compared, 0 differences
OK   loan balances: 1430 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/fineract_t2/before-cdc/summary.json` 0a7dbbf4c01cbab87f9159497305d853f5fcafcf393304980fd8fa750cb2adc8
- `out/fineract_t2/before-cdc/row_counts.tsv` 4bff5b869c340c818e4080f19adc87cf7eff747c9ed5104a14741c4c8f59db29
- `out/fineract_t2/before-cdc/decimal_sums.tsv` 2ce06c1c6fdd6a4baeb98bdaa0e1c1e263e2f34f20d3408d591d2d3c2e77e594
- `out/fineract_t2/before-cdc/date_sums.tsv` 8d059d637dca4c3db025495a98921dd55e782887fe5ac654249d65217434a41b
- `out/fineract_t2/before-cdc/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/fineract_t2/before-cdc/content_sums.tsv` c82ec69ec891a0b5968643cba40cd324b0f0f051fa7afce8bbab700cb1f16841
- `out/fineract_t2/before-cdc/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/fineract_t2/before-cdc/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/fineract_t2/before-cdc/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/fineract_t2/after-cdc/summary.json` af7c63a13325946808d0af32db1d2d80ef3ccdf2af91cc333ebf5d158609c873
- `out/fineract_t2/after-cdc/row_counts.tsv` 774fec9fcae8a5e085ad4ce099487cffcda3a464f7524a80c6abd09feb1ccee4
- `out/fineract_t2/after-cdc/decimal_sums.tsv` 2ce06c1c6fdd6a4baeb98bdaa0e1c1e263e2f34f20d3408d591d2d3c2e77e594
- `out/fineract_t2/after-cdc/date_sums.tsv` 6b37b20bd909d04f71bfbc5cdfca2adff1ffebcbbd21dbdefa6b4bb8a0fb0f70
- `out/fineract_t2/after-cdc/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/fineract_t2/after-cdc/content_sums.tsv` 872f0f8eb99b6b7bfed1d50048e119fccc94d606114c39a0c2ce8a309654da6f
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

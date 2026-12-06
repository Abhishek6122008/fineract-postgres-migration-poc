# Reconciliation report

- Written: 2026-12-05 23:47:37 UTC
- Source snapshot: `out/fineract_t2/before` (mariadb, database `fineract_t2`)
- Target snapshot: `out/fineract_t2/after` (postgres, database `fineract_t2`)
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

- `out/fineract_t2/before/summary.json` 41395cc36f0ac5d7003f3f2c5bceaaad7e369cdfdee8a201877f379832f2d0ce
- `out/fineract_t2/before/row_counts.tsv` 18a341e91667f04d7a8399f48c4f679409c7213e6a77cd0a2b01a211c265a4ab
- `out/fineract_t2/before/decimal_sums.tsv` 2ce06c1c6fdd6a4baeb98bdaa0e1c1e263e2f34f20d3408d591d2d3c2e77e594
- `out/fineract_t2/before/date_sums.tsv` 68044012840bad704e6c64eb31a20d795d7d72971784bed9368664fdfac1c78f
- `out/fineract_t2/before/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/fineract_t2/before/content_sums.tsv` b88ec55e567cb396003d09c8c78e1e3ddd6286b717ad51c0d0fb5f214b854d51
- `out/fineract_t2/before/trial_balance.tsv` 4b2493aa3a79b189cdcf1ec2c40f95e5c53fdebd85fca74883c0c6547b6691f7
- `out/fineract_t2/before/loans.tsv` 7373eb9afbf24dba12dbd628c00cbc2449c1615a331c89341a7024df05059819
- `out/fineract_t2/before/savings.tsv` e667c984e152213ec51951acf41b09569261a59862ee634f87717728b60fe6ff
- `out/fineract_t2/after/summary.json` be0e2eb5c6de917721c3098a8fd29ad307b922b1119902733a1763e258dc1806
- `out/fineract_t2/after/row_counts.tsv` 280522044f4f0e8d3bafbdb7dddb5ecce88dc85c3a50f157b4e54926a2b8bcae
- `out/fineract_t2/after/decimal_sums.tsv` 2ce06c1c6fdd6a4baeb98bdaa0e1c1e263e2f34f20d3408d591d2d3c2e77e594
- `out/fineract_t2/after/date_sums.tsv` 4cef23040957eff75634acadc5ce93bb59b43565d5d48de560bcbe8aa5c0ba42
- `out/fineract_t2/after/time_sums.tsv` 14f119e2aba33e50d3bf81f10f1a665324d085fadc5503186bfc6678116133fe
- `out/fineract_t2/after/content_sums.tsv` 4a7be50274eea91dfd2d27d6f47ef15d01801cbbfaed3304f52d710f5ddeec5d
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

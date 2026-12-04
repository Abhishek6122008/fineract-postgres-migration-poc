# Reconciliation report

- Written: 2026-12-03 23:56:47 UTC
- Source snapshot: `out/before` (mysql, database `fineract_default`)
- Target snapshot: `out/after` (postgres, database `fineract_default`)
- Result: **everything matches**

## Checks

```
OK   row counts per table: 282 compared, 0 differences
OK   sum of every decimal column: 373 compared, 0 differences
OK   every date/time column (count, sum in UTC): 485 compared, 0 differences
OK   every TIME column (count, sum): 1 compared, 0 differences
OK   every other column (count, sum or checksum by id): 2118 compared, 0 differences
OK   trial balance per GL account: 333 compared, 0 differences
OK   loan balances: 140 compared, 0 differences
OK   savings balances: 153 compared, 0 differences
RESULT: everything matches
```

## Snapshot files (SHA-256)

- `out/before/summary.json` 2314b8461715ddb765d68152cabed12ed36714011c0516f7efb3dfe8b4b62241
- `out/before/row_counts.tsv` 9ce18eb1add89b53a4b4e2ef2eb933142936460bfedb9722b267c8eb262450a1
- `out/before/decimal_sums.tsv` 72e135130a3e64b396bed7f531bb6d2df2fbd5d20e9dd30478e778210107e0eb
- `out/before/date_sums.tsv` 0def0051681d26aa493de8c9019792cd6caa4ecc9305c2da5232b41c85dc0e46
- `out/before/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/before/content_sums.tsv` 0d7c07cdf8bd1b5bc66c30783890113985af6bf77344166474671cf9ae302b81
- `out/before/trial_balance.tsv` a3b275eea0ba9b06df4661d7e3b9aa07ac54717b79dd37c57d7d6904cff00f36
- `out/before/loans.tsv` c530cc76c862f7f1aab6e3124dd07958900efde634d6f45114d2e9ece0102ddf
- `out/before/savings.tsv` a3a1a99dfcf7e94e7f17afc9e8437d4bfb2a41813091c8c103212d8cede38b5b
- `out/after/summary.json` 8754a0bfdf91c5c584364dd24151c656a78399ef2b6001c25741dd8c64a8a25d
- `out/after/row_counts.tsv` e427a565cea7196d7131ea26c21d85f76bc8f1b478b83f4e32bafa64b1cbad94
- `out/after/decimal_sums.tsv` 72e135130a3e64b396bed7f531bb6d2df2fbd5d20e9dd30478e778210107e0eb
- `out/after/date_sums.tsv` afe3428ce82419d4868755f69e35416a7bed767985ec6d4aeae6c8566d328a5a
- `out/after/time_sums.tsv` 7e408ae4af37165137e79627edd1317dbd6c4130dbe78765c4c137367d92539e
- `out/after/content_sums.tsv` c11385355d3eedae1021c78191c4c1273149f9d47ce8cc531facd764aae3b345
- `out/after/trial_balance.tsv` cc10e3ed425ca60e8642da1832630990225c76a7f436eb4e9534f75f0cc4511f
- `out/after/loans.tsv` 8e998f278494ef56ad5c53342ddc54879e16fe01670bee67685ee9106fbb98c4
- `out/after/savings.tsv` b41d19fca1741fa2e37bd73566549cbaecc6f7f0ac73e2134475730432fc3a01

## Not compared, or handled by hand

- Tables not copied on purpose: batch_job_execution_seq, batch_job_seq, batch_step_execution_seq, databasechangelog, databasechangeloglock (the target keeps its own Liquibase history; Spring Batch's sequence tables become PostgreSQL sequences).
- Report SQL (`stretchy_report.report_sql`, `stretchy_parameter.parameter_sql`): replaced with the PostgreSQL SQL of a fresh install of the same release (out/pg-report-sql-fixups.sql); reports users wrote themselves are listed in out/reports-to-rewrite.txt and need rewriting by hand.
- Large-object tables (oauth tokens, credit reports): must be empty; the copy stops otherwise.
- Tenant connection host, user and password: set for PostgreSQL, not copied.
- Views, routines, triggers and events on the source: listed in out/source-objects.txt, not copied.
- Text that only matches without case (codes, usernames): see the README, phase 4.

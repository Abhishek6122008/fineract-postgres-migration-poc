# Fineract MariaDB/MySQL → PostgreSQL migration POC

A proof of concept for [FSIP-9](https://cwiki.apache.org/confluence/spaces/FINERACT/pages/406622736/FSIP-9+Standardize+on+PostgreSQL):
copying an Apache Fineract database from MariaDB or MySQL to PostgreSQL, offline in a maintenance window or with
a CDC sync, with Apache SeaTunnel (and pgloader for comparison), and proving the copy is complete with a
reconciliation report. Most of this README uses MariaDB; "MySQL as the source" near the end gives the differences.

Discussion: the dev@fineract.apache.org thread "[Discuss] FSIP-9: Standardize on PostgreSQL (Next steps) zero downtime migrations".

## At a glance

- **What**: scripts and notes for moving a Fineract database from MariaDB or MySQL to PostgreSQL on the same
  release with Apache SeaTunnel: an offline copy in a maintenance window, or a CDC sync so the window only covers
  the last changes; a reconciliation report to keep; rollback before and after go-live.
- **Tested**: Fineract 1.16.1 to PostgreSQL 18.3 on Docker Compose, from MariaDB 12.2 and MySQL 8.4, seeded with
  Fineract's integration tests (small databases, a few tens of MB), with two tenants. Every reconciliation matched.
- **Numbers from the last full run**: offline copy of 84,662 rows in 13 s (16 s for the whole script); with CDC and
  live traffic, 42 s from stopping Fineract to a ready PostgreSQL for two tenants (plus the reconciliation and
  Fineract's 1–2 min start-up); rollback after go-live in 102 s.
- **Next release**: the whole MariaDB flow also passes on Fineract's develop branch (1.17.0-SNAPSHOT), see
  "Fineract's next release (develop)" at the end.
- **Not tested**: large databases, managed databases (RDS and the like), MariaDB GTIDs.
- **Where to look**: the phases below are the steps, with MariaDB as the source; "MySQL as the source" gives the
  differences. The "What we had to handle" lists (phases 3 and 3b) are the problems and their fixes. "Full
  rehearsal" is the last end-to-end run. `results/` holds the reconciliation reports and logs. Fineract report
  bugs found on the way are in phase 4.

## Scope

- In scope: a planned migration from MariaDB or MySQL to PostgreSQL on the same Fineract release, with a reconciliation
  report: an offline copy in a maintenance window, and a CDC sync that keeps PostgreSQL up to date while Fineract still
  runs on the source, so that for large databases the window only has to cover the last changes (phase 3b).
- Not supported: zero-downtime migration (writing to both databases, or a parallel run with a switch-over, as a
  bank open 24x365 would need), and upgrading Fineract in the same window.
- Every tenant: each script works on one tenant database (`DB=<database>`, default `fineract_default`;
  its files go in `out/`, other tenants' in `out/<database>/`). `scripts/copy_all_tenants.sh` copies and
  reconciles every tenant in the MariaDB tenant store, creating the PostgreSQL databases and tenant store rows
  of tenants PostgreSQL doesn't have yet. CDC runs one sync per tenant database, side by side.
- Each step is a script that exits 0 or 1, so a scheduler (cron, Airflow) can run and track the steps; no
  scheduler is provided.
- All results below are for **Fineract 1.16.1** on a small seeded database (about 30 MB). Other releases have
  other schemas and fixes (see phase 4, reports): measure again for the release being moved.
- The compose file is a test harness, not a production setup: Fineract connects to MariaDB as `root` and runs
  with the `test` Spring profile on both sides (the seeding needs it). Don't copy these settings.

## Licences

Everything the POC ships or tells users to run is Category A (Apache-compatible): Apache SeaTunnel and Apache
Fineract (Apache 2.0), the PostgreSQL JDBC driver (BSD), pgloader (PostgreSQL licence, comparison only) and these
scripts. No JDBC driver for MariaDB or MySQL is Category A, so, as for running Fineract itself on MariaDB or MySQL
(see Fineract's README), users download one: SeaTunnel's MySQL connectors need MySQL Connector/J (GPL with the
FOSS exception), and Fineract on MariaDB needs MariaDB Connector/J (LGPL). Neither is in this repository.

## Precautions

Agreed on the dev@ thread; the scripts enforce what they can, the rest is the bank's process.

- Rehearse the whole move on a recent copy of production first (the dry run), timed, and keep its
  reconciliation report: it tells how long the window must be and what needs fixing by hand.
- Take a backup of MariaDB just before the window and check that it restores.
- Stop every Fineract instance and batch worker that uses MariaDB (the copy scripts stop if another session
  is still connected), then record the source numbers (the "before" snapshot), then copy.
- Keep scheduled jobs, webhooks and external events off on the copy while it is checked (phase 4).
- Keep the clocks of the Fineract hosts and MariaDB in sync (NTP): the CDC cutover finds the `m_command` rows
  changed during the sync by their timestamps, with a 5-minute margin.
- Make the go/no-go decision before users work on PostgreSQL (see "Rollback" in phase 4).

## Phase 1: the source (MariaDB)

Uses the official Apache Fineract 1.16.1 binary release, not a build from source.

1. Download and verify the release, and the MariaDB JDBC driver (LGPL, so Fineract can't ship it):

   ```sh
   mkdir -p downloads && cd downloads
   B=https://downloads.apache.org/fineract/1.16.1
   curl -O $B/apache-fineract-bin-1.16.1.tar.gz -O $B/apache-fineract-bin-1.16.1.tar.gz.asc \
        -O $B/apache-fineract-bin-1.16.1.tar.gz.sha512 -O https://downloads.apache.org/fineract/KEYS
   gpg --import KEYS && gpg --verify apache-fineract-bin-1.16.1.tar.gz.asc apache-fineract-bin-1.16.1.tar.gz
   tar xzf apache-fineract-bin-1.16.1.tar.gz apache-fineract-bin-1.16.1/fineract-provider-1.16.1.jar --strip-components=1
   M=https://repo1.maven.org/maven2/org/mariadb/jdbc/mariadb-java-client/3.5.10
   curl -O $M/mariadb-java-client-3.5.10.jar
   ```

2. `cp .env.example .env`, then `docker compose up -d mariadb fineract-mariadb`.
   Fineract creates its schema with Liquibase on first start (about 2 minutes) and answers on https://localhost:8443.
   The release jar uses Spring Boot's `PropertiesLauncher`, so the driver is added with `-Dloader.path=/app/plugins`.

3. Seed data by running integration tests from the Fineract `1.16.1` tag against it
   (they already run on MariaDB in Fineract's CI): clients, groups, centers, charges, loans
   (including reschedules and chargebacks), accounting, provisioning, savings, fixed and recurring deposits,
   shares, account transfers and user-created datatables. The tests talk to `https://localhost:8443` by default
   (`BACKEND_*` variables change that). Compiling them needs a lot of memory, so it runs on its own first:

   ```sh
   git clone --branch 1.16.1 --depth 1 https://github.com/apache/fineract.git && cd fineract
   ./gradlew -Dorg.gradle.jvmargs=-Xmx9g :integration-tests:compileTestJava   # about 4 minutes
   ./gradlew :integration-tests:test -x rat --continue \
     --tests '*.AccountingScenarioIntegrationTest' --tests '*.AccountTransferTest' --tests '*.CenterIntegrationTest' \
     --tests '*.ChargesTest' --tests '*.ClientTest' --tests '*.ClientLoanIntegrationTest' --tests '*.ClientChargesTest' \
     --tests '*.ProvisioningIntegrationTest' --tests '*.ShareAccountIntegrationTests' --tests '*.DatatableIntegrationTest' \
     --tests '*.FixedDepositTest' --tests '*.FlexibleSavingsInterestPostingIntegrationTest' \
     --tests '*.GroupSavingsIntegrationTest' --tests '*.GroupTest' --tests '*.LoanProductTest*' \
     --tests '*.LoanRescheduleRequestTest' --tests '*.LoanTransactionChargebackTest*' \
     --tests '*.LoanTransactionReverseReplayTest' --tests '*.RecurringDepositTest' --tests '*.SavingsAccountsTest' \
     --tests '*.SavingsAccountTransactionDatatableIntegrationTest' --tests '*.SavingsAccountTransactionTest' \
     --tests '*.SavingsInterestPostingIntegrationTest' --tests '*.ShareProductDatatableIntegrationTest' \
     --tests '*.TaxesTest' --tests '*.LoanApplicationRejectionForLoanProductWithPeriodicAccrualAccountingTest'
   ```

   This ran 32 test classes (335 tests, 16 minutes). The tests make up random names and amounts, so another
   run gives other data, and the ids that `write_test.py` and `compare_api.py` use by default
   (`--product 77 --savings 6`, datatable `m_loan_YGBJQ`, `asOn=2026-11-27`) belong to this run: pass your own.

The snapshot that the copy is compared with is taken in phase 3, after every Fineract instance is stopped.

## Phase 2: the target (PostgreSQL)

`docker compose up -d postgres`, then `docker compose up fineract-postgres-schema`.

PostgreSQL 18.3 (the version Fineract 1.16.1's own Docker setup uses). Fineract connects as a
non-superuser `fineract` account, as it would on a managed database. The schema is created with
Fineract's documented `liquibase-only` Spring profile: it runs every Liquibase changeset for the tenant
store and the tenant database, then exits without starting the application or any job (about 30 seconds).
So the empty target has exactly the tables and reference data a PostgreSQL install of the same release has.

Take a snapshot of the fresh target and keep a dump of it (the pgloader run in phase 3 starts from the same state):

```sh
python3 scripts/snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/target-fresh
mkdir -p out/fresh-pg-dump
docker exec poc-postgres pg_dump -U postgres -Fc fineract_default > out/fresh-pg-dump/fineract_default.dump
./scripts/save_report_sql.sh   # PostgreSQL SQL of the seeded reports, put back after each copy
./scripts/find_edited_reports.sh   # seeded reports the bank edited on MariaDB (their edits are lost by the copy)
```

What differs between the MariaDB source and the fresh PostgreSQL target (Fineract 1.16.1; other releases
have other counts):

| | MariaDB (seeded) | PostgreSQL (fresh) |
|---|---|---|
| Tables | 287 | 280 |
| `DATABASECHANGELOG` rows | 2,051 | 2,065 (dialect-specific changesets) |
| Spring Batch id generators | 3 tables (`batch_*_seq`) | real sequences |
| User-created datatables | 4 (2 with uppercase letters in the name) | none yet |
| Sequences | n/a | 253, all need to be moved past the copied ids |

So the copy must: skip `DATABASECHANGELOG*`, not copy the `batch_*_seq` tables but set the matching
PostgreSQL sequences from them, create the user datatables (keeping their exact names), and reset every sequence.

## Phase 3: the copy

Set up SeaTunnel once. It runs on Java 17 or 21 (see item 10 below). Its MySQL connectors need
MySQL Connector/J (GPL, so users download it themselves); `connector-cdc-mysql` is for phase 3b.

```sh
mkdir -p downloads tools && cd downloads
B=https://downloads.apache.org/seatunnel/3.1.0
curl -O $B/apache-seatunnel-3.1.0-bin.tar.gz -O $B/apache-seatunnel-3.1.0-bin.tar.gz.asc \
     -O $B/apache-seatunnel-3.1.0-bin.tar.gz.sha512 -o SEATUNNEL-KEYS https://downloads.apache.org/seatunnel/KEYS
gpg --import SEATUNNEL-KEYS && gpg --verify apache-seatunnel-3.1.0-bin.tar.gz.asc apache-seatunnel-3.1.0-bin.tar.gz
tar xzf apache-seatunnel-3.1.0-bin.tar.gz -C ../tools && S=../tools/apache-seatunnel-3.1.0 M=https://repo1.maven.org/maven2
for c in connector-jdbc connector-cdc-mysql; do curl -o $S/connectors/$c-3.1.0.jar $M/org/apache/seatunnel/$c/3.1.0/$c-3.1.0.jar; done
curl -o $S/lib/mysql-connector-j-9.7.0.jar $M/com/mysql/mysql-connector-j/9.7.0/mysql-connector-j-9.7.0.jar
curl -o $S/lib/postgresql-42.7.13.jar $M/org/postgresql/postgresql/42.7.13/postgresql-42.7.13.jar
cd ..
```

Every Fineract instance on MariaDB is stopped first, batch workers included: the copy scripts stop if any
other session is still connected to the Fineract databases (a precaution only; see "Environments" for
`read_only`). Then, in this order:

```sh
S="python3 -I scripts/snapshot.py"
$S --engine mariadb  --container poc-mariadb  --database fineract_default --out out/before
$S --engine mariadb  --container poc-mariadb  --database fineract_tenants --out out/before-tenants --tenant-tables
./scripts/copy_with_seatunnel.sh   # Apache SeaTunnel 3.1.0 (Zeta engine, local mode) into fineract_default
$S --engine postgres --container poc-postgres --database fineract_default --out out/after
$S --engine postgres --container poc-postgres --database fineract_tenants --out out/after-tenants --tenant-tables
python3 -I scripts/compare.py out/before out/after --report out/reconciliation.md
python3 -I scripts/compare.py out/before-tenants out/after-tenants --report out/reconciliation-tenants.md
./scripts/copy_with_pgloader.sh    # optional: pgloader 3.6.10, for comparison, into fineract_pgl
```

Steps (both tools): empty the Liquibase-created target (keeping `DATABASECHANGELOG`), create the user
datatables the way Fineract does on PostgreSQL (`scripts/gen_datatables_ddl.py`), stop if any other source
table has no table on PostgreSQL, copy, move every sequence past the copied ids (Spring Batch's from MariaDB's
`BATCH_*_SEQ` tables), and put back the PostgreSQL SQL of the seeded reports. The SeaTunnel script then copies
the tenant store's settings (`scripts/copy_tenant_store.py`, item 11 below).

Results on the seeded database (27,485 rows in MariaDB, 25,430 of them copied; 30 MB):

| | SeaTunnel 3.1.0 | pgloader 3.6.10 |
|---|---|---|
| Rows copied | 25,430 | 25,430 |
| Copy time | 13 s (whole script 15 s) | 9 s (whole script 17 s, incl. restoring the schema) |
| Reconciliation | all checks match | all checks match (after fixing a silently skipped table) |

The reconciliation (`snapshot.py` on both sides, then `compare.py`) compares:

- the row count of every copied table (282),
- the sum of every decimal column (373), and the count and sum (in UTC, to the microsecond) of every date and
  timestamp column (485) and of every `TIME` column (1),
- every other column (2,118): integers and booleans by their sum, text, uuid, json and binary values by a
  checksum of MD5(id | value) over the rows, so a changed value, or a value moved to another row, shows up,
- the trial balance (326 GL account/side groups) and every loan and savings account balance,
- in the tenant store: each tenant's name, time zone, country and joined date, the pool settings, and the OIDC
  settings.

It doesn't compare, on purpose: Liquibase's history and Spring Batch's sequence tables (not copied), the
report SQL (replaced, see item 7), and where each tenant database is and how to log in to it (set for
PostgreSQL). `--report` writes all of this, with a SHA-256 of every snapshot file, to a Markdown file to keep
with the migration records (examples in `results/`).

The column checks (`content_sums.tsv`, `time_sums.tsv`) and the tenant store copy were added after a review
on 2026-12-04 and checked on a new run of both copies; see "Re-run after the review" at the end. The phase 3, 4
and 3b numbers before that come from the first runs, which compared the other checks only.

### What we had to handle

1. **SeaTunnel needs MySQL Connector/J.** Its JDBC connector has no MariaDB dialect; the MySQL dialect
   uses `com.mysql.cj` classes and a streaming fetch size the MariaDB driver rejects. Users download
   Connector/J themselves (GPL). SeaTunnel logs `Unsupported MySQL version: 12.2.2-MariaDB` but works.
2. **MariaDB's native `UUID` type** (`m_command.command_id`) is unknown to SeaTunnel: read it as text,
   PostgreSQL casts it back (`stringtype=unspecified` on the sink URL).
3. **Large-object columns**: the PostgreSQL schema stores oauth tokens and credit reports as `oid`, which
   SeaTunnel can't write. They are empty here (tokens just mean users log in again); the generator
   stops if they aren't.
4. **Case of names**: Spring Batch's tables and columns are upper case on MariaDB, lower case on
   PostgreSQL; `stretchy_parameter` has mixed-case columns on both; user datatables keep their case
   (Fineract quotes them on PostgreSQL). SeaTunnel: `TableRename`/`FieldRename` with `table_match_regex`.
   pgloader: two runs (quoted identifiers, then downcased for `BATCH_*`).
5. **pgloader matches table names case-insensitively**: excluding `~/^BATCH_/` also skipped
   `batch_custom_job_parameters`, and pgloader still reported success. The reconciliation caught it.
6. **User datatables** created by SeaTunnel itself were wrong (owner `postgres`, no identity on `id`,
   no foreign keys, `varchar(10)` became `varchar(40)`, `text` became `varchar(65535)`), so they are
   created beforehand in Fineract's own PostgreSQL DDL, owned by Fineract's account.
7. **Seeded reference data has different ids per database**: 91 `m_permission` ids mean different
   permissions on MariaDB and PostgreSQL (same set of codes), so permissions and role mappings both come
   from the source. All 87 seeded reports and 32 report parameters carry MySQL SQL on MariaDB; their
   PostgreSQL SQL is put back from a fresh install. Reports users wrote themselves need rewriting.
8. **Foreign keys during the load**: tables load in parallel, so the sink connects with
   `session_replication_role=replica` (a superuser or `rds_superuser`).
9. **Time zones**: SeaTunnel runs with `-Duser.timezone=UTC` and PostgreSQL in UTC; every date and
   timestamp matched to the microsecond, including `DATETIME` → `timestamp with time zone` columns. This assumes
   every Fineract that wrote to MariaDB ran in UTC (Fineract's image sets `-Duser.timezone=UTC`): check that
   first, or the move into `timestamp with time zone` shifts values in a way the reconciliation can't see.
   `TIME` columns (one in 1.16.1; Fineract's develop branch adds `TIME(6)` columns to savings and account
   transfer transactions) are compared too, but SeaTunnel keeping their microseconds is untested.
10. **SeaTunnel 3.1.0 needs Java 17 or 21.** On Java 23 and later its engine fails with
    `getSubject is not supported`, and `bin/seatunnel.sh` runs the first `java` on `PATH` (not `JAVA_HOME`).
    The script takes `SEATUNNEL_JAVA_HOME` from `.env` and stops on any Java other than 17 or 21.
11. **The tenant store** is created by Liquibase on PostgreSQL from Fineract's environment variables, so its
    settings are not the bank's. `scripts/copy_tenant_store.py` copies each tenant's name, time zone (a wrong one
    shifts every business date), country and dates, the pool settings and the OIDC settings (the client secret
    stays encrypted, so the master password must be the same). It keeps PostgreSQL's host, user and password. A
    tenant PostgreSQL doesn't have yet stops it, unless `--create-missing`: then it creates the tenant's database and
    rows with the server, account and encrypted password of an existing PostgreSQL connection, and a second
    Liquibase run (`docker compose up fineract-postgres-schema`) creates the schema in it. It prints what must be set by hand: here the MariaDB-only JDBC
    parameters `serverTimezone=UTC&useLegacyDatetimeCode=false&sessionVariables=time_zone='-00:00'`.
12. **Report SQL is replaced with checks.** What it replaces is saved first (`out/report-sql-before-fixup.tsv`),
    every update stops the script if its report isn't on the copy with the same id and name, and reports that
    keep their MariaDB SQL (written by users) are listed in `out/reports-to-rewrite.txt`. A bank's own edits to a
    seeded report would be replaced too: `scripts/find_edited_reports.sh` finds them by comparing with a stock
    MariaDB install of the same release (`fineract_stock`, created once by the release's Liquibase), so they can
    be redone in the PostgreSQL SQL.
13. **Tables PostgreSQL doesn't have** (a custom or backup table) stop the copy: SeaTunnel would create them with
    its own types (`ERROR_WHEN_SCHEMA_NOT_EXIST`). Views, routines, triggers and events on MariaDB are not
    copied; they are listed in `out/source-objects.txt` (none here).

## Phase 4: Fineract on the copy

Before Fineract starts on the copy, its webhooks are turned off, so checks don't call the bank's partners
(`sql/unquiet_target.sql` turns the same ones back on at go-live). Scheduled jobs (`POSTGRES_JOBS=false`) and
external events (`FINERACT_EXTERNAL_EVENTS_ENABLED`, off by default) stay off on the copy too. Both instances
run with scheduled jobs off while they are compared, so neither side changes:

```sh
docker exec -i poc-postgres psql -U postgres -d fineract_default < sql/quiet_target.sql
MARIADB_JOBS=false docker compose up -d fineract-mariadb fineract-postgres   # :8443 MariaDB, :8444 the copy
python3 -I scripts/compare_api.py --fresh https://localhost:8445            # same questions to both, diff the JSON
```

Tests that write (new loans, jobs) must never run on the database that goes live. They run on a throw-away
clone of the copy, with its own tenant store pointing at it:

```sh
docker compose stop fineract-postgres                       # CREATE DATABASE ... TEMPLATE needs no one connected
docker exec poc-postgres psql -U postgres -c "CREATE DATABASE fineract_check TEMPLATE fineract_default OWNER fineract" \
  -c "CREATE DATABASE fineract_tenants_check TEMPLATE fineract_tenants OWNER fineract"
docker exec poc-postgres psql -U postgres -d fineract_tenants_check \
  -c "UPDATE tenant_server_connections SET schema_name = 'fineract_check' WHERE schema_name = 'fineract_default'"
docker compose run -d --name poc-fineract-check -p 127.0.0.1:8446:8443 \
  -e FINERACT_HIKARI_JDBC_URL=jdbc:postgresql://postgres:5432/fineract_tenants_check \
  -e FINERACT_DEFAULT_TENANTDB_NAME=fineract_check \
  -e FINERACT_MODE_BATCH_MANAGER_ENABLED=true -e FINERACT_MODE_BATCH_WORKER_ENABLED=true fineract-postgres
python3 -I scripts/write_test.py --target https://localhost:8446 --database fineract_check
python3 -I scripts/jobs_test.py --target https://localhost:8446 --database fineract_check
docker rm -f poc-fineract-check && docker exec poc-postgres psql -U postgres \
  -c "DROP DATABASE fineract_check" -c "DROP DATABASE fineract_tenants_check"
```

(The phase 4 results below come from the first run, where these tests ran on `fineract_default` itself.)

`--fresh` is optional: a third Fineract on a fresh PostgreSQL install of the same release (the phase 2 dump,
no copied data). A call that fails on the copy is tried there too, to tell copy problems from PostgreSQL ones:

```sh
docker exec poc-postgres psql -U postgres -c "CREATE DATABASE fineract_fresh OWNER fineract" \
  -c "CREATE DATABASE fineract_tenants_fresh OWNER fineract"
docker exec -i poc-postgres pg_restore -U fineract -d fineract_fresh --no-owner < out/fresh-pg-dump/fineract_default.dump
docker compose run -d --name poc-fineract-fresh -p 127.0.0.1:8445:8443 \
  -e FINERACT_HIKARI_JDBC_URL=jdbc:postgresql://postgres:5432/fineract_tenants_fresh \
  -e FINERACT_DEFAULT_TENANTDB_NAME=fineract_fresh fineract-postgres
```

**Start-up.** Fineract 1.16.1 starts on the copy in 1 to 2 minutes, like on MariaDB. Liquibase has nothing to
do: the copy keeps the target's own `DATABASECHANGELOG` (2,065 rows before and after).

**Same answers** (Fineract 1.16.1). `compare_api.py` makes 1,126 read-only calls on each side, with every id taken from the
MariaDB source: reference data, every client, group and center, every loan with its schedule and
transactions, every savings, deposit and share account, all journal entries, the datatable rows, and every
seeded report.

| | Calls | Result |
|---|---|---|
| Reference data | 85 | 77 same, 6 same items in another order, 1 differs (datatable dropdown, below), 1 same error (`/jobs` with jobs off) |
| Lists | 8 | 7 same, 1 differs (loan list total, below) |
| Clients | 600 | 597 same, 3 same items in another order |
| Groups and centers | 42 | 41 same, 1 same items in another order |
| Loans (with schedule, transactions, charges) | 138 | 125 same, 13 same items in another order (charges) |
| Savings, fixed and recurring deposits | 153 | all same |
| Share accounts | 11 | all same |
| Datatable rows | 2 | all same |
| Reports | 87 | 3 same, 44 same rows (see below), 4 differ, 24 fail on PostgreSQL, 12 fail on both |

Lists in another order come from queries without `ORDER BY`; the items are the same.

What differs, and why:

1. **A datatable dropdown lost its choices (caused by the data).** Its column points at the code
   `TST_TST_TST`, but the code is stored as `tst_tst_tst`. MariaDB's default collation compares text without
   case, so the link worked there by accident; PostgreSQL compares exactly, so the dropdown offers no choices
   (writing a value still works). This is the one difference that comes from the data itself. A query on
   MariaDB finds such links before the move (code columns whose code only matches when case is ignored).
2. **Loan list total**: `/loans` reports `totalFilteredRecords` 0 on MariaDB and 138 on PostgreSQL. Fineract counts
   rows with `SQL_CALC_FOUND_ROWS`/`FOUND_ROWS()` on MySQL and MariaDB only; PostgreSQL gets the right number.
3. **Reports (Fineract 1.16.1): 24 fail on PostgreSQL, and fail the same way on a fresh PostgreSQL install**, so not
   because of the copy (`results/reports-failing-on-postgresql.txt`):
   - 22 loan reports with a currency filter: Fineract 1.16 binds the "all currencies" value `-1` as a number and
     PostgreSQL won't compare it with the text column `currency_code` (`character varying = bigint`; MariaDB
     converts silently). A real currency code such as `USD` is rejected by the number check on both databases.
   - Happy Birthday (`function pg_catalog.extract(unknown, integer) does not exist`) and TxnRunningBalances
     (`DATE $1`, not valid with a bound parameter).
4. **Reports: 4 give different results.** ClientTrendsByWeek and LoanTrendsByWeek (week numbers one apart:
   MySQL's `WEEK()` and PostgreSQL's ISO weeks), Dormant Prospects (the PostgreSQL SQL uses
   `DATE_PART('MONTH', AGE(...))`, which is only the months part, 0 to 11; MySQL's `TIMESTAMPDIFF(MONTH, ...)` counts
   all months: 149 rows instead of 151), and GeneralLedgerReport Table (the PostgreSQL version has no
   `account_name` column). 44 more return the same rows, but with lower-case column names (PostgreSQL folds
   unquoted aliases) and PostgreSQL type names.
   The full rehearsal (below) a week later found 3 more, because the data and the date had moved on:
   **Loan fully repaid** (loans closed 1 to 1,000 days ago: none on the first run's date) returns 385 rows on
   PostgreSQL against 91 on MariaDB, as its PostgreSQL version groups by every repayment installment as well as the
   loan; and the two **monthly Trends** reports leave out today's rows on MariaDB for part of the day. The MySQL
   versions end their range at `DATE(NOW())`, and Fineract replaces `NOW()` with the server's time (UTC here) but
   `CURDATE()` and `CURRENT_DATE` with the tenant's business date, so between the tenant's midnight and UTC's
   (00:00 to 05:30 for a tenant in India) MariaDB uses yesterday. Neither comes from the copy (the reconciliation
   matched), and none of these 7 is covered by FINERACT-2976.
5. **The 12 failing on both** are the 3 Email reports (no runner for that type) and 9 that fail on MariaDB too
   with the placeholder parameters the script passes; not looked into further.

Fineract's develop branch, after 1.16.1, fixes the currency filter, Happy Birthday, TxnRunningBalances and five
`CAST(… AS CHAR)` reports (FINERACT-2976, changeset `0293_fix_stretchy_report_sql`), so the next release should be
measured again. `save_report_sql.sh` takes the report SQL from a fresh install of the same release, so those
fixes reach the copy without a script change.

**Behaviour users will notice** (the same on any PostgreSQL install, because PostgreSQL compares text exactly):

| | MariaDB | PostgreSQL |
|---|---|---|
| Log in as `MIFOS` (user is `mifos`) | 200 | 401 |
| Tenant header `DEFAULT` (tenant is `default`) | 200 | 400 |
| Client search `aziel` (client is `Aziel`) | 2 found | 0 found |
| Create `Bob` when `bob` exists (a unique code, username or external id) | rejected as a duplicate | accepted (expected from the collations; not tested) |

**New work on the copy** (`write_test.py`): create a client; take a loan through apply, approve, disburse
and a repayment; deposit into savings; add a row to a copied datatable; create a new datatable, add a row,
delete both. All work, the new ids follow the copied ones (the sequences were moved correctly), and the new
journal entries balance. (The seeded source is itself 4.22 out of balance on a few EUR loan transactions;
the copy has exactly the same.)

**Scheduled jobs** (`jobs_test.py`): Update Loan Arrears Ageing, Update Trial Balance Details and Loan COB
all succeed; Spring Batch's ids continue after the copied ones.

**Rollback.** MariaDB is not touched after the copy: its snapshot still matches the one taken before the copy.
Rolling back is starting Fineract on MariaDB again (52 s here, with jobs on). Anything done on PostgreSQL after
the switch is not in MariaDB, so the go/no-go decision has to be made before users work on PostgreSQL.

**Rollback after go-live.** Once users have worked on PostgreSQL, going back means copying PostgreSQL back into
MariaDB, with the business's agreement and in a window of its own (Fineract stopped). `scripts/rollback_to_mariadb.sh`
does it per tenant database, into a new database (default `<database>_rollback`), and leaves the old MariaDB
database as it was:

```sh
docker compose stop fineract-postgres
./scripts/rollback_to_mariadb.sh            # PostgreSQL fineract_default -> MariaDB fineract_default_rollback
python3 -I scripts/snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/rollback/source
python3 -I scripts/snapshot.py --engine mariadb --container poc-mariadb --database fineract_default_rollback --out out/rollback/target
python3 -I scripts/compare.py out/rollback/source out/rollback/target --report out/rollback/reconciliation.md
# then point the MariaDB tenant store at it and start Fineract on MariaDB (the script prints the SQL)
```

1. An empty schema of the same release, by Fineract's own Liquibase (`fineract-mariadb-schema`, `liquibase-only`).
2. Checks before anything is copied: values that differ only by case under a unique key of MariaDB (usernames,
   codes, external ids created on PostgreSQL: MariaDB compares text without case, so they would clash; values that
   differ only by accents aren't found here, and the copy stops on them with a duplicate-key error), and datatables
   created or changed on PostgreSQL after go-live (their MariaDB DDL comes from the old database: create them by
   hand first). If a check fails, the new database is dropped again.
3. The user datatables, with the DDL of the old MariaDB database.
4. SeaTunnel copies every table back (`scripts/gen_seatunnel_rollback_job.py`; upper-case names for Spring Batch's
   tables). Its MySQL catalog doesn't know MariaDB's `UUID` type either, so the one table with such a column,
   `m_command`, goes straight from PostgreSQL's `COPY` into MariaDB's `LOAD DATA`.
5. Spring Batch's sequence tables are moved to PostgreSQL's sequence values; `AUTO_INCREMENT` follows the copied
   ids by itself.
6. Every report gets back the MySQL SQL it had in the old MariaDB database (the bank's own edits included); reports
   created on PostgreSQL are listed, as their SQL needs rewriting for MySQL.

Tested after a simulated go-live (on PostgreSQL: a new client, loan, savings deposit and datatable rows, and a new
report): a planted case-only duplicate (`CaseTest`/`casetest` codes) stopped it at step 2 and the empty database was
dropped; without it the rollback took 93 s (64–74 s of that is Liquibase), 84,125 rows plus `m_command`, and the
reconciliation (PostgreSQL against the rolled-back MariaDB) matched on every check. Fineract then started on the
rolled-back database: the client created on PostgreSQL was there, `write_test.py` passed with new ids following the
copied ones, and two scheduled jobs ran with Spring Batch's ids continuing (51 → 53).

**Environments.** The copy is the same everywhere; what changes is the switch-over and the database's limits.

- systemd or bare metal: stop every Fineract service (and batch workers) on every host, change the datasource
  settings (`FINERACT_HIKARI_*`, the tenant store connection) and start them again.
- Docker Compose: as in this POC, with environment variables.
- Kubernetes: scale the Fineract and batch worker deployments to 0, change the ConfigMap/Secret, roll out.
- Managed databases (not tested): the sink's `session_replication_role=replica` needs a superuser
  (`rds_superuser` on Amazon RDS; other providers not checked). The CDC source needs `binlog_format=ROW`,
  `binlog_row_image=FULL` and long enough binlog retention through the provider's parameter settings (on RDS,
  `mysql.rds_set_configuration('binlog retention hours', …)`), and `REPLICATION SLAVE, REPLICATION CLIENT, RELOAD`.
- In production Fineract should use its own MariaDB account, not `root`: then `SET GLOBAL read_only = ON` can block
  writes during the window (accounts with `SUPER` or `READ_ONLY ADMIN` bypass it).
- Fineract's develop branch changes some defaults after 1.16.1 (for example the connection pool's isolation level
  and a setting that blocks webhooks to private addresses); check the release notes of the release being moved.

## Phase 3b: CDC sync while Fineract keeps running

For large databases the offline copy makes the maintenance window as long as the copy. With CDC (change data
capture) SeaTunnel copies everything once while Fineract keeps running on MariaDB, then follows MariaDB's
binary log and applies every insert, update and delete to PostgreSQL. The window then only covers the last
few seconds of changes. A sync that stops (on purpose or by a crash) resumes from where it was, without
copying everything again. It uses the phase 4 checks afterwards.

```sh
docker compose up -d mariadb                 # config/mariadb/conf.d/binlog.cnf turns the binlog on (restart)
docker compose up -d fineract-mariadb        # Fineract keeps working the whole time
./scripts/cdc_start.sh                       # CDC account, empty target, job, engine; first copy, then the binlog
./scripts/traffic.sh > out/traffic.log &     # optional: API traffic on MariaDB (inserts, updates, deletes)
./scripts/cdc_pause.sh                       # pause: stop with a savepoint
./scripts/cdc_resume.sh                      # resume after a pause or a crash
# maintenance window:
docker compose stop fineract-mariadb         # every instance that writes to MariaDB
./scripts/cdc_cutover.sh                     # catch up, stop, copy the rest, sequences, report SQL, tenant store
python3 -I scripts/snapshot.py --engine mariadb --container poc-mariadb --database fineract_default --out out/before-cdc
python3 -I scripts/snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/after-cdc
python3 -I scripts/compare.py out/before-cdc out/after-cdc --report out/reconciliation-cdc.md
# and the tenant store, as in phase 3; then sql/quiet_target.sql and phase 4
```

What the run did: the sync started with Fineract running on MariaDB with its scheduled jobs on. Then
`traffic.sh` ran 415 rounds of API calls (about one per second), each one creating a client and renaming it,
taking a loan through apply, approve, disburse and repayment, depositing into savings, and adding two
datatable rows and deleting one. During that, the sync was paused for a minute (savepoint) and resumed, and
the SeaTunnel engine was killed (`kill -9`), left down for a minute, restarted and resumed.

| | Result |
|---|---|
| First copy (275 tables, about 54,000 rows, Fineract running) | 2 min |
| Pause with a savepoint, 1 min of traffic, resume | resumed from the savepoint, the backlog applied |
| Engine killed, 1 min of traffic, restart, resume | resumed from the last checkpoint, nothing copied again |
| Cutover, from stopping Fineract to a ready PostgreSQL | **11 s**: Fineract stop 3 s, catch up 1 s, savepoint 2 s, copying 4 tables again 4 s, the rest 1 s |
| Reconciliation (`compare.py`) | everything matches: 282 tables, 70,993 rows, 373 decimal and 485 date/time columns, trial balance (326 groups), 1,272 loans, 153 savings accounts |
| Client names (1,434 clients; 1,133 renamed, 415 of them during this sync, the rest by an earlier test run before it) | same hash of id and names on both sides (a one-off query then; `content_sums.tsv` now checks every column this way) |
| API comparison (`compare_api.py`, 5,662 calls) | the same 6 known differences as the offline copy (phase 4), nothing new |
| `write_test.py`, `jobs_test.py` on the copy | pass |

Compared with the offline copy on the same data (about 71,000 rows after the traffic): the offline script takes
16 s, all of it inside the window, and that part grows with the database (hours for large ones). With CDC the
window held 11 s: the catch-up, which depends on the changes still in flight, and the four tables the sync can't
follow (see 2 and 3 below). Those were copied again in full at cutover in this run; they are now copied at the
start and only their changes since then at cutover (see "Re-run after the review"), so the window depends on the
changes made during the sync, not on the size of the database. Both then need the reconciliation and Fineract's
start-up (1–2 min). The offline timings were taken with the binlog on (the compose file always
turns it on), as a database that will use CDC would have it.

### What we had to handle (CDC)

1. **MariaDB works, though SeaTunnel doesn't list it.** The MySQL-CDC source documents MySQL 5.5–8.0; with
   MariaDB 12.2 (binlog file and position, no GTIDs) the first copy, the binlog phase, savepoints and restores all
   worked. It logs `Unsupported MySQL version: 12.2.2-MariaDB` and carries on. MariaDB's own GTIDs weren't tested.
2. **MariaDB's `UUID` type again.** SeaTunnel's MySQL type list has no `UUID`, and the CDC source has no
   per-table query to read `m_command.command_id` as text, so `m_command` is left out of the sync. (Fineract
   1.16.1 and develop never write that column: it is NULL in every row.) It has a primary key and every write sets
   one of its timestamps, so it is copied at the start of the sync and, at cutover, only rows with a new id or a
   timestamp after the start (less 5 minutes for clock differences) are upserted (`scripts/cdc_followup.py`).
   The real fix is a `UUID` mapping in SeaTunnel's MySQL types.
3. **Tables without a primary key** can't take updates or deletes by key. Two have a unique key on both sides,
   which the job declares (`table-names-config`). Three have no key at all. They are copied at the start too, and
   at cutover: `m_trial_balance` (only inserted, one batch per new date) from the last `created_date` at the start,
   `BATCH_JOB_EXECUTION_PARAMS` (written once per job run) from the last `JOB_EXECUTION_ID`, and
   `c_external_service_properties` (a few settings rows) in full. If a table then has a different row count on
   the two sides (a row deleted on MariaDB during the sync), it is copied again in full. Primary keys on those
   tables in Fineract would let the sync follow them.
4. **Large-object tables** (`oauth_access_token`, `oauth_refresh_token`, `m_creditreport`) must stay empty, as in
   the batch copy; the cutover checks.
5. **Checkpoints default to `/tmp`** (`/tmp/seatunnel/checkpoint_snapshot`), which a reboot clears, and then the
   sync can't resume. `seatunnel/engine.yaml.template` keeps them in `data/seatunnel/checkpoints`.
6. **A job restored from a checkpoint gets a new id**, so the scripts find the sync by its name
   (`job.name = "fineract-cdc-sync-<database>"`) through the engine's REST API. `-r <id>` restores from a savepoint;
   `--restore-with-checkpoint <id>` (on its own, not with `-r`) after a crash, with the id of the job that died,
   which is the name of its checkpoint folder.
7. **Knowing it has caught up**: the cutover writes a value into a heartbeat table on MariaDB (its own
   database, `cdc_heartbeat`, not Fineract's) and waits until it arrives on PostgreSQL, then stops the job with
   a savepoint, which writes out everything read before it.
8. **The binlog** has to be row-based with full row images (`binlog_format=ROW`, `binlog_row_image=FULL`), which
   `log_bin` needs a MariaDB restart to turn on. It must be kept longer than the longest pause
   (`binlog_expire_logs_seconds`, 7 days here), and it grows fast: 138 MB in about 30 minutes of this traffic.
9. **The CDC account** needs only `RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT` and `SELECT` on
   the Fineract and heartbeat databases.
10. **No schema changes during the sync.** The job follows the tables that existed when it started. The cutover
    stops if a datatable or any column was added or changed (`out/cdc-columns-at-start.tsv`); upgrading Fineract
    during the sync should wait until after the move.
11. **The first copy is slower than the batch copy** (2 min against 12 s here): it reads every table in
    chunks without locking it, while Fineract keeps writing.
12. **The cutover only goes on after a clean savepoint.** If the sync doesn't stop with `SAVEPOINT_DONE`, the
    cutover stops before changing anything on PostgreSQL. After that point the sync is stopped for good: if a later
    step fails, fix the cause and run `scripts/cdc_cutover.sh --after-stop`, which runs steps 4 to 9 again (each
    can run twice); don't resume the sync. `cdc_start.sh` and `cdc_resume.sh` keep the job id in
    `out/cdc-job-id`, so a resume always restores that job.
13. **Several tenants**: one sync per tenant database (`DB=<database> ./scripts/cdc_start.sh`), each with its own
    job name, MariaDB replica ids (`server-id`) and files in `out/<database>/`; the cutovers run one after the
    other in the same window, as one Fineract serves every tenant.

## Re-run after the review (2026-12-04)

A review of every script against Fineract's develop branch (1,070 commits after 1.16.1) led to the changes
listed above: column checks for every column and for `TIME` columns, the tenant store copy and check, report SQL
replaced with checks, a stop on unknown tables, the savepoint check at cutover, the check that no other session is
connected, the schema check during CDC, webhooks off on the copy, and the pgloader script running from a fresh
clone. The scripts needed no change for develop's new tables and columns: they read tables, keys and types from
the databases at run time. Run again on the same data (MariaDB as left by phase 3b, 70,993 rows to copy):

| | Result |
|---|---|
| SeaTunnel batch copy | 70,993 rows, copy 20 s, whole script 23 s |
| Reconciliation | everything matches, including the 2,118 other columns, the `TIME` column and the tenant store |
| Same reconciliation with 4 values changed on the copy on purpose (two first names swapped, a middle name, a foreign key, a boolean) | each one found |
| Tenant store with the source's time zone, pool size and an OIDC row changed on purpose | the differences found, then copied, then everything matches |
| CDC: start, pause, resume (from the saved job id), a change on MariaDB and back, cutover | cutover 16 s with the new steps; reconciliation: everything matches |
| The "Fineract stopped" check with another session connected to MariaDB | stops the script |
| pgloader from the rendered `.load` files | 70,993 rows; everything matches |

The reconciliation reports of this run are in `results/`.

## Fixing the remaining limitations (2026-12-04)

After the review, four limitations were left; they are fixed and tested on the same local setup:

| Limitation | Fix | Test |
|---|---|---|
| The CDC window grew with `m_command` (copied again in full) | the four tables the sync can't follow are copied at the start, and only their changes at cutover (`cdc_followup.py`) | Fineract on MariaDB with jobs on and API traffic during the sync, an old `m_command` row changed and another deleted: the cutover copied only the changed rows (1 `m_command` row instead of 584), noticed the deleted row by the row counts and copied that table again in full; reconciliation matches. Run again with `--after-stop` and a stale row on PostgreSQL: only the follow-up copy, the row fixed. (`m_trial_balance` is all on one date in this seed, so its follow-up was the whole table; on real data it's the last day.) |
| One tenant only | `copy_all_tenants.sh`, `copy_tenant_store.py --create-missing`, per-tenant files, job names and replica ids | a second tenant on MariaDB (a copy of the first with changes): its PostgreSQL database and rows created, Liquibase built its schema, both tenants copied and reconciled, the tenant store too; tenant 1's source against tenant 2's copy fails, as it should; Fineract on PostgreSQL answers each tenant with its own data; two CDC syncs side by side, both cutovers and reconciliations pass |
| Rollback after go-live not tested | `rollback_to_mariadb.sh` (see phase 4) | after new work on PostgreSQL: stopped by a planted case-only duplicate; then 93 s, reconciliation matches, Fineract on the rolled-back MariaDB takes new work and runs jobs |
| A bank's edits to seeded reports go unseen | `find_edited_reports.sh` against a stock MariaDB install | a planted edit to report 1 on tenant 2 found; none on tenant 1 |

The same work found and fixed a bug from before the review: the cutover's large-object check read its table list
in a loop whose `docker exec -i` swallowed the rest of the list, so only the first of the three tables was checked.

Still not covered: managed databases (no cloud account here), a large real-world database, MariaDB GTIDs, and
whether every Fineract that wrote to MariaDB ran in UTC (a precaution, checked by the bank).

## Full rehearsal (2026-12-04)

Everything above, run once more from a fresh PostgreSQL in the README's order, with two tenants, in 28 minutes
(the existing PostgreSQL data was moved aside; MariaDB stayed as the source):

| Step | Result |
|---|---|
| Phase 2: fresh target, report SQL, edited-report check | Liquibase 34 s; 87 reports, 32 parameters saved; no edited seeded reports on either tenant |
| Phase 3: `copy_all_tenants.sh` | tenant 2's database created, both tenants copied (16 s and 17 s) and reconciled, tenant store reconciled; 76 s in all |
| pgloader comparison | 84,662 rows, everything matches |
| Phase 4: API comparison | entity data the same; the reports as described above |
| Phase 4: write and job tests on a clone | pass |
| Phase 3b: two syncs with traffic (309 rounds, no failures) and jobs on, a pause and resume, a `kill -9` of the engine and resume of both | both cutovers reconcile; window 42 s for both tenants (Fineract stop 3 s, cutovers 17 s and 22 s) |
| Go-live, new work on PostgreSQL, rollback | 102 s (72 s Liquibase), everything matches, Fineract on the rolled-back MariaDB takes new work |

It found two problems, both fixed: the clone command in phase 4 pointed every tenant at the clone (now only the
default tenant's row), and the list of webhooks turned off on the copy was kept from an earlier copy (now
dropped when the target is emptied, and topped up when the switch-off runs again).

## MySQL as the source (2026-12-04)

The same scripts with `SOURCE_ENGINE=mysql`: MySQL 8.4 (`mysql:8.4`, the version Fineract's own
`docker-compose-mysql.yml` starts) and Fineract 1.16.1 on it run with `docker compose --profile mysql`, on
ports 3307 and 8447. Seeded with the same integration tests as MariaDB (372 tests, 0 failures, 17 min:
`BACKEND_PORT=8447` before the Gradle command in phase 1).

```sh
# Fineract on MySQL needs MySQL Connector/J too (GPL, so not in this repository):
curl -o downloads/mysql-connector-j-9.7.0.jar \
  https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/9.7.0/mysql-connector-j-9.7.0.jar
export SOURCE_ENGINE=mysql
docker compose --profile mysql up -d mysql fineract-mysql
./scripts/copy_all_tenants.sh                                    # offline copy, reconciled
TRAFFIC_ARGS="--savings 85 --datatable m_loan_6LM41" ./scripts/traffic.sh > out/traffic.log &   # ids of this seed
./scripts/cdc_start.sh ... ./scripts/cdc_cutover.sh             # as in phase 3b
```

| | Result |
|---|---|
| Offline copy (25,342 rows) | 12 s; everything matches, every column included |
| Fineract on the copy (`compare_api.py --source https://localhost:8447`, 1,132 calls) | all client, group, loan, savings, share and datatable data the same; the reports as below |
| CDC with Fineract on MySQL (jobs on, 242 rounds of traffic, no failures), a pause and resume, cutover | cutover 16 s, the follow-up copy 22 rows; everything matches |

What is different from MariaDB:

1. **Booleans.** MySQL 8 declares Fineract's boolean columns as plain `TINYINT` (MariaDB: `TINYINT(1)`, which the
   driver reads as a boolean), so SeaTunnel sends them as numbers and PostgreSQL refused them. While copying,
   `sql/mysql_boolean_cast.sql` adds a cast from smallint to boolean through text (0 and 1 become false and true, any
   other value fails); the copy scripts drop it again (at cutover for CDC).
2. **`m_command.command_id` is `CHAR(36)`** on MySQL, not a UUID type, so CDC follows `m_command` like any other
   table; only the three tables without a key are copied at the start and caught up at cutover.
3. **MySQL 8.4 works with SeaTunnel's MySQL-CDC source**, although its documentation lists MySQL 5.5 to 8.0
   (the first copy, the binlog phase, a savepoint pause and resume were tested; GTIDs were not).
4. **Reports that fail on MySQL itself**, not on the copy: 12 seeded reports fail on Fineract 1.16.1 on MySQL 8.4 and
   work on PostgreSQL: three under MySQL 8's `ONLY_FULL_GROUP_BY` (Loans Awaiting Disbursal Summary by Month,
   Obligation Met Loans Summary, Active Loans in last installment Summary; FINERACT-2976 fixes them on develop) and
   nine SMS-type reports (`ONLY_FULL_GROUP_BY`, a missing `m_loan_paid_in_advance` view, a syntax error).
5. **Not done for MySQL**: the rollback after go-live and the edited-report check build on a stock MariaDB install;
   they stop with a message when `SOURCE_ENGINE=mysql`.

## Fineract's next release (develop, 2026-12-06)

To check the scripts don't depend on 1.16.1, the whole MariaDB flow ran again on Fineract's develop branch:
the official image `apache/fineract:develop` (1.17.0-SNAPSHOT, built 2026-12-04), through
`docker-compose.develop.yml`, which runs every Fineract service on that image instead of the release jar:

```sh
export COMPOSE_FILE=docker-compose.yml:docker-compose.develop.yml   # FINERACT_DEVELOP_TAG picks another image tag
```

This is the path an installation would take: the 1.16.1 MariaDB data (two tenants) was upgraded by develop's own
Liquibase (2,051 to 2,161 changesets), then moved to a PostgreSQL schema built by the same image (2,177
changesets, 284 tables). The scripts needed no change for develop's schema.

| Step | Result |
|---|---|
| Offline copy of both tenants | 97,146 and 84,781 rows; everything matches, the tenant store too |
| Fineract on the copy (`compare_api.py`, 7,530 calls) | all client, group, loan, savings, share and datatable data the same; no report fails on PostgreSQL any more (FINERACT-2976) |
| Write and job tests on a clone | pass (develop moved to Spring Batch 6; its ids continue from the copied ones) |
| CDC for both tenants with traffic and jobs on, the engine killed (`kill -9`) and resumed | both cutovers reconcile |
| Go-live, new work on PostgreSQL, rollback to MariaDB | everything matches |

Found on the way:

- `find_edited_reports.sh` compared develop's reports with a 1.16.1 stock install and flagged the three that
  FINERACT-2976 fixed. It now checks the stock install is on the same release (same Liquibase changesets) and
  builds it again if not.
- Develop's new `transaction_time` columns (savings and account transfers) are `TIME(6)` on PostgreSQL but plain
  `TIME` on MariaDB, where Liquibase drops the precision: MariaDB keeps whole seconds. The copy carries what
  MariaDB holds (tested with values set to the microsecond); Fineract only fills the column when an API call
  passes `transactionTime`.
- With the reports now running on PostgreSQL, more of them return different results; they are added to
  FINERACT-3378 (Active Loans - Summary counts every loan as in arrears, TxnRunningBalances has no Amount column,
  four reports return dates as timestamps).

# Fineract MariaDB → PostgreSQL migration POC

A proof of concept for [FSIP-9](https://cwiki.apache.org/confluence/spaces/FINERACT/pages/406622736/FSIP-9+Standardize+on+PostgreSQL):
copying an Apache Fineract database from MariaDB to PostgreSQL offline, in a maintenance window,
with Apache SeaTunnel (and pgloader for comparison), and proving the copy is complete with a reconciliation report.

Discussion: the dev@fineract.apache.org thread "[Discuss] FSIP-9: Standardize on PostgreSQL (Next steps) zero downtime migrations".

## Scope

- In scope: a planned migration from MariaDB to PostgreSQL on the same Fineract release, with a reconciliation report:
  an offline copy in a maintenance window, and a CDC sync that keeps PostgreSQL up to date while Fineract still runs
  on MariaDB, so that for large databases the window only has to cover the last changes (phase 3b).
- Not supported: writing to both databases in parallel, upgrading Fineract in the same window.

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
   shares, account transfers and user-created datatables.

4. Take the "before" snapshot:

   ```sh
   python3 scripts/snapshot.py --engine mariadb --container poc-mariadb --database fineract_default --out out/before
   python3 scripts/snapshot.py --engine mariadb --container poc-mariadb --database fineract_tenants --out out/before-tenants --tenant-tables
   ```

   It records the exact row count of every table, the sum of every DECIMAL column, the trial balance
   (journal entries per GL account and side), and the balances of every loan and savings account.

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
```

What differs between the MariaDB source and the fresh PostgreSQL target (same release):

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

Every Fineract instance on MariaDB is stopped first. Then:

```sh
./scripts/copy_with_seatunnel.sh   # Apache SeaTunnel 3.1.0 (Zeta engine, local mode) into fineract_default
./scripts/copy_with_pgloader.sh    # pgloader 3.6.10, for comparison, into fineract_pgl
python3 scripts/snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/after-seatunnel
python3 scripts/compare.py out/before out/after-seatunnel
```

Steps (both tools): empty the Liquibase-created target (keeping `DATABASECHANGELOG`), create the user
datatables the way Fineract does on PostgreSQL (`scripts/gen_datatables_ddl.py`), copy, move every
sequence past the copied ids (Spring Batch's from MariaDB's `BATCH_*_SEQ` tables), and put back the
PostgreSQL SQL of the seeded reports.

Results on the seeded database (27,485 rows, 30 MB):

| | SeaTunnel 3.1.0 | pgloader 3.6.10 |
|---|---|---|
| Rows copied | 25,430 | 25,430 |
| Copy time | 13 s (whole script 15 s) | 9 s (whole script 17 s, incl. restoring the schema) |
| Reconciliation | all checks match | all checks match (after fixing a silently skipped table) |

The reconciliation compares row counts of 282 tables, sums of 373 decimal columns, count and sum (UTC)
of 485 date/time columns, the trial balance (326 GL account/side groups), and every loan (138) and
savings account (153) balance.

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
   timestamp matched to the microsecond, including `DATETIME` → `timestamp with time zone` columns.
10. **SeaTunnel 3.1.0 needs Java 17 or 21.** On Java 23 and later its engine fails with
    `getSubject is not supported`, and `bin/seatunnel.sh` runs the first `java` on `PATH` (not `JAVA_HOME`).
    The script takes `SEATUNNEL_JAVA_HOME` from `.env` and stops early on a newer Java.

## Phase 4: Fineract on the copy

Both instances run with scheduled jobs off while they are compared, so neither side changes:

```sh
MARIADB_JOBS=false docker compose up -d fineract-mariadb fineract-postgres   # :8443 MariaDB, :8444 the copy
python3 -I scripts/compare_api.py --fresh https://localhost:8445            # same questions to both, diff the JSON
python3 -I scripts/write_test.py                                            # new work on the copy
POSTGRES_JOBS=true docker compose up -d fineract-postgres && python3 -I scripts/jobs_test.py
```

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

**Same answers.** `compare_api.py` makes 1,126 read-only calls on each side, with every id taken from the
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
3. **Reports: 24 fail on PostgreSQL, and fail the same way on a fresh PostgreSQL install**, so not because of the copy
   (`out/api-compare/reports-failing-on-postgresql.txt`):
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
5. **The 12 failing on both** are the 3 Email reports (no runner for that type) and 9 that fail on MariaDB too
   with the placeholder parameters the script passes; not looked into further.

**Behaviour users will notice** (the same on any PostgreSQL install, because PostgreSQL compares text exactly):

| | MariaDB | PostgreSQL |
|---|---|---|
| Log in as `MIFOS` (user is `mifos`) | 200 | 401 |
| Tenant header `DEFAULT` (tenant is `default`) | 200 | 400 |
| Client search `aziel` (client is `Aziel`) | 2 found | 0 found |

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
tools/apache-seatunnel-3.1.0/bin/seatunnel.sh -s <job id>   # pause: stop with a savepoint
./scripts/cdc_resume.sh                      # resume after a pause or a crash
# maintenance window:
docker compose stop fineract-mariadb         # every instance that writes to MariaDB
./scripts/cdc_cutover.sh                     # catch up, stop, copy the rest, sequences, report SQL
python3 scripts/snapshot.py --engine mariadb --container poc-mariadb --database fineract_default --out out/before-cdc
python3 scripts/snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/after-cdc
python3 scripts/compare.py out/before-cdc out/after-cdc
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
| Reconciliation (`compare.py`) | everything matches: 282 tables, 73,048 rows, 373 decimal and 485 date/time columns, trial balance, 1,272 loans, 153 savings accounts |
| Client names (1,434 clients; 1,133 renamed, 415 of them during this sync, the rest by an earlier test run before it) | same hash of id and names on both sides |
| API comparison (`compare_api.py`, 5,662 calls) | the same 6 known differences as the offline copy (phase 4), nothing new |
| `write_test.py`, `jobs_test.py` on the copy | pass |

Compared with the offline copy on the same data (about 71,000 rows after the traffic): the offline script takes
16 s, all of it inside the window, and that part grows with the database (hours for large ones). With CDC the
window holds 11 s: the catch-up and the tables that are copied again (see 2 and 3 below), which don't grow
with the rest of the database. Both then need the reconciliation and Fineract's start-up (1–2 min).

### What we had to handle (CDC)

1. **MariaDB works, though SeaTunnel doesn't list it.** The MySQL-CDC source documents MySQL 5.5–8.0; with
   MariaDB 12.2 (binlog file and position, no GTIDs) the first copy, the binlog phase, savepoints and restores all
   worked. It logs `Unsupported MySQL version: 12.2.2-MariaDB` and carries on. MariaDB's own GTIDs weren't tested.
2. **MariaDB's `UUID` type again.** The CDC source has no per-table query to read `m_command.command_id` as text,
   so `m_command` is left out of the sync and copied again at cutover (585 rows here). It gets a row per
   command, so on a big install it makes the window longer. The real fix is in SeaTunnel's MySQL type mapping.
3. **Tables without a primary key** can't take updates or deletes by key. Two have a unique key on both sides,
   which the job declares (`table-names-config`). Three have no key at all (`m_trial_balance`,
   `c_external_service_properties`, `BATCH_JOB_EXECUTION_PARAMS`) and are copied again at cutover. Primary keys
   on those tables in Fineract would remove this step.
4. **Large-object tables** (`oauth_access_token`, `oauth_refresh_token`, `m_creditreport`) must stay empty, as in
   the batch copy; the cutover checks.
5. **Checkpoints default to `/tmp`** (`/tmp/seatunnel/checkpoint_snapshot`), which a reboot clears, and then the
   sync can't resume. `seatunnel/engine.yaml.template` keeps them in `data/seatunnel/checkpoints`.
6. **A job restored from a checkpoint gets a new id**, so the scripts find the sync by its name
   (`job.name = "fineract-cdc-sync"`) through the engine's REST API. `-r <id>` restores from a savepoint;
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
    stops if a datatable was added; adding columns or upgrading Fineract during the sync wasn't tested and
    should wait until after the move.
11. **The first copy is slower than the batch copy** (2 min against 12 s here): it reads every table in
    chunks without locking it, while Fineract keeps writing.


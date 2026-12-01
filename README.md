# Fineract MariaDB → PostgreSQL migration POC

A proof of concept for [FSIP-9](https://cwiki.apache.org/confluence/spaces/FINERACT/pages/406622736/FSIP-9+Standardize+on+PostgreSQL):
copying an Apache Fineract database from MariaDB to PostgreSQL offline, in a maintenance window,
with Apache SeaTunnel (and pgloader for comparison), and proving the copy is complete with a reconciliation report.

Discussion: the dev@fineract.apache.org thread "[Discuss] FSIP-9: Standardize on PostgreSQL (Next steps) zero downtime migrations".

## Scope

- In scope: a planned, offline migration from MariaDB to PostgreSQL on the same Fineract release, with a reconciliation report.
- Not supported: zero downtime / CDC, running both databases in parallel with switch-over, upgrading Fineract in the same window.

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

Set up SeaTunnel once. Its MySQL connectors need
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

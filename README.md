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

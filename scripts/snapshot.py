#!/usr/bin/env python3
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements. See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership. The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License. You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied. See the License for the
# specific language governing permissions and limitations
# under the License.
"""Take a reconciliation snapshot of a Fineract database.

Runs the same checks on MariaDB or PostgreSQL (through the database's own
command-line client inside its container) and writes tab-separated files
that can be compared between the source and the copy:

  row_counts.tsv     exact row count of every table
  decimal_sums.tsv   sum of every DECIMAL/NUMERIC column of every table
  date_sums.tsv      count and sum (microseconds, in UTC) of every date and timestamp column
  time_sums.tsv      count and sum (microseconds) of every TIME column
  content_sums.tsv   count and checksum of every other column: integers and booleans are summed;
                     text, uuid, json and binary values are hashed together with the row's id,
                     so a changed value or a value moved to another row shows up
  trial_balance.tsv  journal entry count and amount per GL account and side
  loans.tsv          outstanding balances of every loan
  savings.tsv        balance of every savings account

With --tenant-tables (the tenant store database) it also writes tenants.tsv,
tenant_connections.tsv (pool settings only, no host, user or password) and oidc.tsv.

Usage:
  snapshot.py --engine mariadb  --container poc-mariadb  --database fineract_default --out out/before
  snapshot.py --engine mysql    --container poc-mysql    --database fineract_default --out out/before
  snapshot.py --engine postgres --container poc-postgres --database fineract_default --out out/after
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The source database: MariaDB (default) or MySQL, chosen with SOURCE_ENGINE (scripts/lib.sh sets it for the
# shell scripts). Both are queried with the same SQL; only the container, client and port differ.
SOURCE_ENGINE = os.environ.get("SOURCE_ENGINE", "mariadb")
SOURCE_CONTAINER, SOURCE_CLIENT, SOURCE_PORT = {
    "mariadb": ("poc-mariadb", "mariadb", "3306"), "mysql": ("poc-mysql", "mysql", "3307")}[SOURCE_ENGINE]


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


class Db:
    def __init__(self, engine, container, database, user, password, client="mariadb"):
        self.engine, self.container, self.database, self.client = engine, container, database, client
        self.user, self.password = user, password

    def quote(self, name):
        return f"`{name}`" if self.engine == "mariadb" else f'"{name}"'

    def text(self, expr):
        return f"CAST({expr} AS CHAR)" if self.engine == "mariadb" else f"CAST({expr} AS TEXT)"

    def query(self, sql):
        """Run SQL in a UTC session, return rows as lists of strings (NULL becomes 'null')."""
        sql = ("SET time_zone = '+00:00';\n" if self.engine == "mariadb" else "SET TIME ZONE 'UTC';\n") + sql
        if self.engine == "mariadb":
            cmd = ["docker", "exec", "-i", "-e", f"MYSQL_PWD={self.password}", self.container,
                   self.client, f"-u{self.user}", "-B", "-N", self.database]
            null = "NULL"
        else:
            cmd = ["docker", "exec", "-i", "-e", f"PGPASSWORD={self.password}", self.container,
                   "psql", "-U", self.user, "-d", self.database, "-X", "-q", "-A", "-t",
                   "-F", "\t", "-P", "null=NULL", "-v", "ON_ERROR_STOP=1"]
            null = "NULL"
        result = subprocess.run(cmd, input=sql, capture_output=True, text=True)
        if result.returncode != 0:
            sys.exit(f"query failed on {self.engine}:\n{result.stderr}\n--- SQL ---\n{sql[:2000]}")
        rows = []
        for line in result.stdout.splitlines():
            if line == "":
                continue
            rows.append(["null" if v == null else v for v in line.split("\t")])
        return rows

    def tables(self):
        schema = "DATABASE()" if self.engine == "mariadb" else "'public'"
        return [r[0] for r in self.query(
            f"SELECT table_name FROM information_schema.tables "
            f"WHERE table_schema = {schema} AND table_type = 'BASE TABLE' ORDER BY table_name;")]

    def decimal_columns(self):
        schema = "DATABASE()" if self.engine == "mariadb" else "'public'"
        kind = "'decimal'" if self.engine == "mariadb" else "'numeric'"
        return self.query(
            f"SELECT table_name, column_name FROM information_schema.columns "
            f"WHERE table_schema = {schema} AND data_type = {kind} ORDER BY table_name, column_name;")


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write("\t".join(header) + "\n")
        for row in rows:
            f.write("\t".join(row) + "\n")


def union_all(db, parts, chunk=200):
    rows = []
    for i in range(0, len(parts), chunk):
        rows += db.query("\nUNION ALL\n".join(parts[i:i + chunk]) + ";")
    return rows


# Column types per engine for content_sums.tsv. Decimal, date/time and TIME columns have their own files.
INTEGER = {"mariadb": {"tinyint", "smallint", "mediumint", "int", "bigint"},
           "postgres": {"smallint", "integer", "bigint", "oid"}}
BOOLEAN = {"mariadb": {"bit"}, "postgres": {"boolean"}}
TEXT = {"mariadb": {"char", "varchar", "tinytext", "text", "mediumtext", "longtext", "uuid", "json", "enum", "set"},
        "postgres": {"character", "character varying", "text", "uuid", "json", "jsonb"}}
BINARY = {"mariadb": {"binary", "varbinary", "tinyblob", "blob", "mediumblob", "longblob"}, "postgres": {"bytea"}}


def content_sums(db, schema, tables):
    """Count and checksum of every integer, boolean, text, uuid, json and binary column, one scan per table.

    Integers and booleans: the sum. Text and binary: the sum of the first 32 bits of MD5(id | value) over the rows
    (MD5(value) where the table has no id column), the same bytes on both engines.
    """
    m = db.engine == "mariadb"
    cols = db.query(f"SELECT table_name, column_name, data_type FROM information_schema.columns "
                    f"WHERE table_schema = {schema} ORDER BY table_name, ordinal_position;")
    by_table = {}
    for t, c, dt in cols:
        if t in tables:  # not views
            by_table.setdefault(t, []).append((c, dt))

    def check(c, dt, keyed):
        q = db.quote(c)
        if dt in INTEGER[db.engine]:
            return f"SUM({q})" if m else f"SUM({q}::bigint)"
        if dt in BOOLEAN[db.engine]:
            return f"SUM({q} + 0)" if m else f"SUM({q}::int)"
        if dt in BINARY[db.engine]:
            v = f"MD5({q})" if m else f"md5({q})"
        elif dt in TEXT[db.engine]:
            v = f"CAST({q} AS CHAR)" if m else f"{q}::text"
        else:
            return None
        if m:
            v = f"CONCAT(`id`, '|', {v})" if keyed else v
            return f"SUM(CAST(CONV(LEFT(MD5({v}), 8), 16, 10) AS UNSIGNED))"
        v = f"\"id\"::text || '|' || {v}" if keyed else v
        return f"SUM(('x' || left(md5({v}), 8))::bit(32)::bigint)"

    statements, layout = [], []
    for t, columns in by_table.items():
        keyed = any(c.lower() == "id" for c, _ in columns)
        parts, names = [], []
        for c, dt in columns:
            expr = check(c, dt, keyed)
            if expr:
                parts += [db.text(f"COUNT({db.quote(c)})"), db.text(expr)]
                names.append(c.lower())
        if names:
            statements.append(f"SELECT {', '.join(parts)} FROM {db.quote(t)};")
            layout.append((t.lower(), names))

    rows = []
    for i in range(0, len(statements), 50):
        result = db.query("\n".join(statements[i:i + 50]))
        if len(result) != len(statements[i:i + 50]):
            sys.exit("content_sums: unexpected number of result rows")
        for (t, names), values in zip(layout[i:i + 50], result):
            for j, c in enumerate(names):
                rows.append([t, c, values[2 * j], values[2 * j + 1]])
    rows.sort()
    return rows


def write_tenant_store(db, out):
    """The tenant store settings that matter after a move (no host, user or password: those differ on purpose)."""
    tenants = db.query("SELECT identifier, name, timezone_id, " + db.text("country_id") + ", " + db.text("joined_date")
                       + " FROM tenants ORDER BY identifier;")
    write_tsv(out / "tenants.tsv", ["identifier", "name", "timezone_id", "country_id", "joined_date"], tenants)
    pool = ["auto_update", "pool_initial_size", "pool_validation_interval", "pool_remove_abandoned",
            "pool_remove_abandoned_timeout", "pool_log_abandoned", "pool_abandon_when_percentage_full",
            "pool_test_on_borrow", "pool_max_active", "pool_min_idle", "pool_max_idle", "pool_suspect_timeout",
            "pool_time_between_eviction_runs_millis", "pool_min_evictable_idle_time_millis"]
    conns = db.query("SELECT t.identifier, " + ", ".join(db.text(f"c.{p}") for p in pool)
                     + " FROM tenants t JOIN tenant_server_connections c ON c.id = t.oltp_id ORDER BY t.identifier;")
    write_tsv(out / "tenant_connections.tsv", ["identifier"] + pool, conns)
    oidc = db.query("SELECT tenant_id, provider_type, issuer_uri, client_id, " + db.text("enabled")
                    + " FROM m_tenant_oidc_config ORDER BY tenant_id;")
    write_tsv(out / "oidc.tsv", ["tenant_id", "provider_type", "issuer_uri", "client_id", "enabled"], oidc)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--engine", choices=["mariadb", "mysql", "postgres"], required=True)
    p.add_argument("--container", required=True)
    p.add_argument("--database", required=True)
    p.add_argument("--user")
    p.add_argument("--out", required=True)
    p.add_argument("--tenant-tables", action="store_true",
                   help="the tenant store database: its settings instead of the balances")
    a = p.parse_args()

    env = load_env()
    if a.engine in ("mariadb", "mysql"):  # same SQL; MySQL is queried with its own client
        db = Db("mariadb", a.container, a.database, a.user or "root", env["MARIADB_ROOT_PASSWORD"],
                client="mysql" if a.engine == "mysql" else "mariadb")
    else:
        db = Db("postgres", a.container, a.database, a.user or "postgres", env["POSTGRES_PASSWORD"])

    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()

    tables = db.tables()
    counts = union_all(db, [f"SELECT '{t.lower()}', {db.text('COUNT(*)')} FROM {db.quote(t)}" for t in tables])
    counts.sort()
    write_tsv(out / "row_counts.tsv", ["table", "rows"], counts)

    columns = db.decimal_columns()
    sums = union_all(db, [f"SELECT '{t.lower()}', '{c.lower()}', {db.text(f'SUM({db.quote(c)})')} FROM {db.quote(t)}"
                          for t, c in columns])
    sums.sort()
    write_tsv(out / "decimal_sums.tsv", ["table", "column", "sum"], sums)

    # Dates and times: count and sum of microseconds since 1970-01-01 per column, read in UTC,
    # so a shifted time zone or a truncated fraction shows up. Scales to large tables.
    if db.engine == "mariadb":
        kinds = "('date', 'datetime', 'timestamp')"
        micros = lambda c: f"SUM(TIMESTAMPDIFF(MICROSECOND, '1970-01-01', {db.quote(c)}))"
        schema = "DATABASE()"
    else:
        kinds = "('date', 'timestamp without time zone', 'timestamp with time zone')"
        micros = lambda c: (f"SUM((EXTRACT(EPOCH FROM ({db.quote(c)}::timestamp - TIMESTAMP '1970-01-01')) "
                            f"* 1000000)::numeric(30,0))")
        schema = "'public'"
    date_cols = db.query(f"SELECT table_name, column_name FROM information_schema.columns "
                         f"WHERE table_schema = {schema} AND data_type IN {kinds} ORDER BY table_name, column_name;")
    dates = union_all(db, [f"SELECT '{t.lower()}', '{c.lower()}', {db.text(f'COUNT({db.quote(c)})')}, "
                           f"{db.text(micros(c))} FROM {db.quote(t)}" for t, c in date_cols])
    dates.sort()
    write_tsv(out / "date_sums.tsv", ["table", "column", "non_null", "sum_micros_since_1970_utc"], dates)

    # TIME columns (time of day, no date): count and sum of microseconds since midnight.
    if db.engine == "mariadb":
        time_kind = "('time')"
        tmicros = lambda c: (f"SUM(HOUR({db.quote(c)}) * 3600000000 + MINUTE({db.quote(c)}) * 60000000 "
                             f"+ SECOND({db.quote(c)}) * 1000000 + MICROSECOND({db.quote(c)}))")
    else:
        time_kind = "('time without time zone')"
        tmicros = lambda c: f"SUM((EXTRACT(EPOCH FROM {db.quote(c)}) * 1000000)::numeric(30,0))"
    time_cols = db.query(f"SELECT table_name, column_name FROM information_schema.columns "
                         f"WHERE table_schema = {schema} AND data_type IN {time_kind} ORDER BY table_name, column_name;")
    times = union_all(db, [f"SELECT '{t.lower()}', '{c.lower()}', {db.text(f'COUNT({db.quote(c)})')}, "
                           f"{db.text(tmicros(c))} FROM {db.quote(t)}" for t, c in time_cols])
    times.sort()
    write_tsv(out / "time_sums.tsv", ["table", "column", "non_null", "sum_micros_since_midnight"], times)

    content = content_sums(db, schema, set(tables))
    write_tsv(out / "content_sums.tsv", ["table", "column", "non_null", "checksum"], content)

    summary = {
        "engine": a.engine, "database": a.database,
        "tables": len(tables), "rows": sum(int(r[1]) for r in counts),
        "decimal_columns": len(columns), "date_columns": len(date_cols), "time_columns": len(time_cols),
        "content_columns": len(content),
    }

    if a.tenant_tables:
        write_tenant_store(db, out)
    else:
        tb = db.query(f"SELECT {db.text('account_id')}, {db.text('type_enum')}, {db.text('COUNT(*)')}, "
                      f"{db.text('SUM(amount)')} FROM acc_gl_journal_entry "
                      f"GROUP BY account_id, type_enum ORDER BY account_id, type_enum;")
        write_tsv(out / "trial_balance.tsv", ["gl_account_id", "type_enum(1=credit,2=debit)", "entries", "amount"], tb)

        loans = db.query("SELECT " + ", ".join(db.text(c) for c in [
            "id", "loan_status_id", "principal_outstanding_derived", "interest_outstanding_derived",
            "fee_charges_outstanding_derived", "penalty_charges_outstanding_derived",
            "total_outstanding_derived"]) + " FROM m_loan ORDER BY id;")
        write_tsv(out / "loans.tsv", ["id", "status", "principal_out", "interest_out", "fees_out",
                                      "penalties_out", "total_out"], loans)

        savings = db.query("SELECT " + ", ".join(db.text(c) for c in [
            "id", "status_enum", "account_balance_derived"]) + " FROM m_savings_account ORDER BY id;")
        write_tsv(out / "savings.tsv", ["id", "status", "balance"], savings)
        summary.update({"journal_entry_groups": len(tb), "loans": len(loans), "savings_accounts": len(savings)})

    summary["seconds"] = round(time.time() - started, 1)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()

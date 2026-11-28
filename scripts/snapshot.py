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
  trial_balance.tsv  journal entry count and amount per GL account and side
  loans.tsv          outstanding balances of every loan
  savings.tsv        balance of every savings account

Usage:
  snapshot.py --engine mariadb  --container poc-mariadb  --database fineract_default --out out/before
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


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


class Db:
    def __init__(self, engine, container, database, user, password):
        self.engine, self.container, self.database = engine, container, database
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
                   "mariadb", f"-u{self.user}", "-B", "-N", self.database]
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


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--engine", choices=["mariadb", "postgres"], required=True)
    p.add_argument("--container", required=True)
    p.add_argument("--database", required=True)
    p.add_argument("--user")
    p.add_argument("--out", required=True)
    p.add_argument("--tenant-tables", action="store_true",
                   help="only row counts and decimal sums (for the tenant store database)")
    a = p.parse_args()

    env = load_env()
    if a.engine == "mariadb":
        db = Db("mariadb", a.container, a.database, a.user or "root", env["MARIADB_ROOT_PASSWORD"])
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

    summary = {
        "engine": a.engine, "database": a.database,
        "tables": len(tables), "rows": sum(int(r[1]) for r in counts),
        "decimal_columns": len(columns), "date_columns": len(date_cols),
    }

    if not a.tenant_tables:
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

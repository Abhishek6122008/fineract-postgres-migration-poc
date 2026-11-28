#!/usr/bin/env bash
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
#
# Phase 2: save the PostgreSQL SQL of the reports and report parameters that Liquibase seeds, from the
# fresh target before anything is copied into it. The copied rows carry MariaDB/MySQL SQL, so the copy
# scripts put these back afterwards (out/pg-report-sql-fixups.sql).
# Usage: scripts/save_report_sql.sh [database]   (default fineract_default)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
DB=${1:-fineract_default}
OUT=out/pg-report-sql-fixups.sql
mkdir -p out
q() { docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" poc-postgres psql -U postgres -d "$DB" -X -q -At -v ON_ERROR_STOP=1 -c "$1"; }

# A fresh install has no clients; after a copy it has MariaDB's rows, and MySQL SQL would be saved.
if [ "$(q 'SELECT count(*) FROM m_client')" != 0 ]; then
  echo "FAILED: $DB already holds copied data. Run this on the fresh target, before any copy." >&2
  exit 1
fi
{
  echo "-- PostgreSQL SQL of the reports and report parameters that Liquibase seeds, taken from a fresh PostgreSQL install of the same release."
  echo "-- Applied after the copy, because the copied rows carry MariaDB/MySQL SQL."
  q "SELECT format('UPDATE stretchy_report SET report_sql = %L WHERE id = %s AND report_name = %L;', report_sql, id, report_name) FROM stretchy_report ORDER BY id"
  q "SELECT format('UPDATE stretchy_parameter SET parameter_sql = %L WHERE id = %s AND parameter_name = %L;', parameter_sql, id, parameter_name) FROM stretchy_parameter ORDER BY id"
} > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"
echo "wrote $OUT: $(grep -c '^UPDATE stretchy_report' "$OUT") reports, $(grep -c '^UPDATE stretchy_parameter' "$OUT") parameters"

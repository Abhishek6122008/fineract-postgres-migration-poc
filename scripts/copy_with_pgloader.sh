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
# Phase 3 comparison: the same copy with pgloader, into a second database (fineract_pgl) restored
# from the dump of the fresh, Liquibase-created PostgreSQL schema. Run scripts/copy_with_seatunnel.sh first:
# it writes out/datatables.sql, which this uses too.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
DB=fineract_pgl
# pgloader 3.6.10, pinned (the image's "latest" tag moves).
PGLOADER_IMAGE=ghcr.io/dimitri/pgloader@sha256:a1d4a78e78a64e46cd3fc7dfc57d24eb91ffb1a5520f2b1f55631815e3658d6e
[ -s out/datatables.sql ] || { echo "Run scripts/copy_with_seatunnel.sh first (it writes out/datatables.sql)." >&2; exit 1; }
pgx() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e "PGOPTIONS=-c client_min_messages=warning" poc-postgres "$@"; }
step() { printf '%-42s' "$1"; }
took() { echo "$(( $(date +%s) - $1 ))s"; }

all=$(date +%s)
t=$(date +%s); step "0. fresh schema into $DB"
pgx psql -U postgres -X -q -c "DROP DATABASE IF EXISTS $DB" -c "CREATE DATABASE $DB OWNER fineract"
pgx pg_restore -U postgres -d "$DB" --no-comments < out/fresh-pg-dump/fineract_default.dump
took "$t"
t=$(date +%s); step "1. empty it, create user datatables"
pgx psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 < sql/prepare_target.sql
pgx psql -U fineract -d "$DB" -X -q -v ON_ERROR_STOP=1 < out/datatables.sql
took "$t"
# The .load files hold placeholder passwords; the real ones from .env go into a copy under out/ (git-ignored).
urlenc() { python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$1"; }
mkdir -p out/pgloader
for f in main batch; do
  sed -e "s|mysql://root:mariadb-poc@|mysql://root:$(urlenc "$MARIADB_ROOT_PASSWORD")@|" \
      -e "s|postgresql://postgres:postgres-poc@|postgresql://postgres:$(urlenc "$POSTGRES_PASSWORD")@|" \
      "pgloader/$f.load" > "out/pgloader/$f.load"
done
for f in main batch; do
  t=$(date +%s); step "2. pgloader ($f.load)"
  docker run --rm --network fineract-pg-migration-poc_default -v "$PWD/out/pgloader:/conf:ro" "$PGLOADER_IMAGE" \
    pgloader "/conf/$f.load" > "out/pgloader-$f.log" 2>&1 || { echo "FAILED, see out/pgloader-$f.log"; exit 1; }
  took "$t"
  grep "Total import time" "out/pgloader-$f.log" | sed 's/^ */     /'
done
t=$(date +%s); step "3. reset sequences, restore report SQL"
read -r job exe stp < <(docker exec -e MYSQL_PWD="$MARIADB_ROOT_PASSWORD" poc-mariadb mariadb -uroot -N -B fineract_default -e \
  "SELECT (SELECT ID FROM BATCH_JOB_SEQ), (SELECT ID FROM BATCH_JOB_EXECUTION_SEQ), (SELECT ID FROM BATCH_STEP_EXECUTION_SEQ)")
pgx psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 -v batch_job_seq="$job" -v batch_job_execution_seq="$exe" \
  -v batch_step_execution_seq="$stp" < sql/after_copy.sql > /dev/null
pgx psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 < out/pg-report-sql-fixups.sql > /dev/null
took "$t"
echo "total: $(took "$all")"

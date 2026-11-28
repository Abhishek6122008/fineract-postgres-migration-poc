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
# Phase 3: offline copy of the Fineract tenant database from MariaDB to PostgreSQL with SeaTunnel.
# Every Fineract instance writing to MariaDB must be stopped first.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a

DB=${DB:-fineract_default}
SEATUNNEL_HOME=${SEATUNNEL_HOME:-tools/apache-seatunnel-3.1.0}
LOG=out/seatunnel-copy.log
mkdir -p out

pg() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 "$@"; }
maria() { docker exec -i -e MYSQL_PWD="$MARIADB_ROOT_PASSWORD" poc-mariadb mariadb -uroot -N -B "$DB" "$@"; }
step() { printf '%-42s' "$1"; }
took() { echo "$(( $(date +%s) - $1 ))s"; }

# SeaTunnel 3.1.0's engine needs Java 17 or 21 (Java 23 and later drop Subject.getSubject, which it uses).
# bin/seatunnel.sh runs the first "java" on PATH, so the chosen one goes first.
export JAVA_HOME="${SEATUNNEL_JAVA_HOME:-${JAVA_HOME:-}}"
[ -n "$JAVA_HOME" ] && export PATH="$JAVA_HOME/bin:$PATH"
java_bin=java
java_major=$("$java_bin" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java.specification.version = //p')
if [ -z "$java_major" ] || [ "$java_major" -gt 21 ]; then
  echo "SeaTunnel 3.1.0 needs Java 17 or 21, found '${java_major:-none}' ($java_bin): set SEATUNNEL_JAVA_HOME in .env." >&2
  exit 1
fi

if docker ps --format '{{.Names}}' | grep -q '^poc-fineract-mariadb$'; then
  echo "Fineract is still running on MariaDB: stop it first (docker compose stop fineract-mariadb)." >&2
  exit 1
fi

all=$(date +%s)
t=$(date +%s); step "1. empty the PostgreSQL target"; pg < sql/prepare_target.sql; took "$t"

t=$(date +%s); step "1b. create user datatables"
python3 -I scripts/gen_datatables_ddl.py --database "$DB" > /dev/null
# Drop leftovers as the superuser (a previous run may have left tables Fineract's account can't drop),
# then create them as the account Fineract uses, so it owns them.
grep '^DROP TABLE' out/datatables.sql | pg > /dev/null
docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U fineract -d "$DB" -X -q -v ON_ERROR_STOP=1 < out/datatables.sql
took "$t"

t=$(date +%s); step "2. generate the SeaTunnel job"; python3 -I scripts/gen_seatunnel_job.py --database "$DB" > /dev/null; took "$t"

t=$(date +%s); step "3. copy with SeaTunnel"
JAVA_OPTS="-Duser.timezone=UTC" "$SEATUNNEL_HOME/bin/seatunnel.sh" --config seatunnel/full-copy.conf -m local > "$LOG" 2>&1 \
  || { echo "FAILED, see $LOG"; exit 1; }
took "$t"
grep -E "Total (Read|Write|Failed) Count" "$LOG" | sed 's/^/     /'

t=$(date +%s); step "4. reset sequences"
read -r job exe stp < <(maria -e "SELECT (SELECT ID FROM BATCH_JOB_SEQ), (SELECT ID FROM BATCH_JOB_EXECUTION_SEQ), (SELECT ID FROM BATCH_STEP_EXECUTION_SEQ)")
pg -v batch_job_seq="$job" -v batch_job_execution_seq="$exe" -v batch_step_execution_seq="$stp" < sql/after_copy.sql > /dev/null
took "$t"

t=$(date +%s); step "5. restore PostgreSQL report SQL"; pg < out/pg-report-sql-fixups.sql > /dev/null; took "$t"

echo "total: $(took "$all")"

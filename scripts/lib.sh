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
# Shared by the copy scripts (sourced from the POC folder): settings, database helpers, SeaTunnel's Java.

set -a; . ./.env; set +a
DB=${DB:-fineract_default}
SEATUNNEL_HOME=${SEATUNNEL_HOME:-tools/apache-seatunnel-3.1.0}
# Files of one tenant database (generated jobs, lists, logs): out/ for the default tenant, out/<database>/ for
# the others. Files shared by every tenant (report SQL, engine settings, tenant store) stay in out/.
OUT=out; [ "$DB" = fineract_default ] || OUT=out/$DB
mkdir -p "$OUT"

# psql as the superuser (needed for session_replication_role and for dropping leftovers), and as Fineract's account.
pg() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 "$@"; }
pg_app() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U fineract -d "$DB" -X -q -v ON_ERROR_STOP=1 "$@"; }
# The source: MariaDB (default) or MySQL (SOURCE_ENGINE=mysql, docker compose --profile mysql). Same SQL for both.
SOURCE_ENGINE=${SOURCE_ENGINE:-mariadb}
case "$SOURCE_ENGINE" in
  mariadb) SOURCE_CONTAINER=poc-mariadb SOURCE_CLIENT=mariadb SOURCE_FINERACT=poc-fineract-mariadb SOURCE_API=https://localhost:8443 ;;
  mysql)   SOURCE_CONTAINER=poc-mysql   SOURCE_CLIENT=mysql   SOURCE_FINERACT=poc-fineract-mysql   SOURCE_API=https://localhost:8447 ;;
  *) echo "SOURCE_ENGINE must be mariadb or mysql" >&2; exit 1 ;;
esac
export SOURCE_ENGINE SOURCE_CONTAINER SOURCE_CLIENT SOURCE_FINERACT SOURCE_API
maria() { docker exec -i -e MYSQL_PWD="$MARIADB_ROOT_PASSWORD" "$SOURCE_CONTAINER" "$SOURCE_CLIENT" -uroot -N -B "$DB" "$@"; }
step() { printf '%-46s' "$1"; }
took() { echo "$(( $(date +%s) - $1 ))s"; }

fineract_on_mariadb_stopped() {
  if docker ps --format '{{.Names}}' | grep -q "^$SOURCE_FINERACT\$"; then
    echo "Fineract is still running on $SOURCE_ENGINE: stop it first (docker compose stop ${SOURCE_FINERACT#poc-})." >&2
    exit 1
  fi
  # Any other session on the Fineract databases (another Fineract node, a batch worker, a report tool) could
  # still write. The CDC sync's own account is expected.
  local others
  others=$(maria -e "SELECT COUNT(*) FROM information_schema.processlist WHERE id <> CONNECTION_ID()
    AND user NOT IN ('seatunnel_cdc', 'system user', 'event_scheduler') AND db IN ('$DB', 'fineract_tenants')")
  if [ "$others" != 0 ]; then
    echo "FAILED: $others other sessions are connected to $DB or fineract_tenants (a Fineract node, a batch worker or a tool): stop them first." >&2
    maria -e "SELECT id, user, host, db, command, time FROM information_schema.processlist WHERE id <> CONNECTION_ID()
      AND user NOT IN ('seatunnel_cdc', 'system user', 'event_scheduler') AND db IN ('$DB', 'fineract_tenants')" >&2
    exit 1
  fi
}

# MySQL source: a cast that lets SeaTunnel's smallint values into boolean columns while copying (see the SQL).
boolean_cast_on()  { [ "$SOURCE_ENGINE" != mysql ] || pg < sql/mysql_boolean_cast.sql; }
boolean_cast_off() { pg < sql/mysql_boolean_cast_drop.sql; }

# The seeded reports' PostgreSQL SQL (scripts/save_report_sql.sh). What it replaces is saved first, each UPDATE
# stops the script if its report isn't on the copy, and reports that keep the source's SQL (written by users,
# so MySQL SQL that needs rewriting) are listed.
restore_report_sql() {
  # (Not again on a re-run after a failure: the file would then hold the PostgreSQL SQL.)
  [ -n "${KEEP_REPORT_SQL_BEFORE:-}" ] && [ -s "$OUT/report-sql-before-fixup.tsv" ] || \
  pg -c "COPY (SELECT 'report', id, report_name, report_sql FROM stretchy_report UNION ALL
                SELECT 'parameter', id, parameter_name, parameter_sql FROM stretchy_parameter ORDER BY 1, 2) TO STDOUT" \
    > "$OUT/report-sql-before-fixup.tsv"
  pg < out/pg-report-sql-fixups.sql > /dev/null
  local fixed
  fixed=$(sed -n 's/.*WHERE id = \([0-9]*\) AND report_name = .*/\1/p' out/pg-report-sql-fixups.sql | paste -sd, -)
  pg -Atc "SELECT id || ' ' || report_name FROM stretchy_report WHERE id NOT IN (${fixed:-0}) ORDER BY id" \
    > "$OUT/reports-to-rewrite.txt"
  [ -s "$OUT/reports-to-rewrite.txt" ] && echo "     $(wc -l < "$OUT/reports-to-rewrite.txt") reports keep their MariaDB SQL and need rewriting: $OUT/reports-to-rewrite.txt"
  return 0
}

# SeaTunnel 3.1.0's engine needs Java 17 or 21 (Java 23 and later drop Subject.getSubject, which it uses).
# bin/seatunnel.sh runs the first "java" on PATH, so the chosen one goes first.
seatunnel_java() {
  export JAVA_HOME="${SEATUNNEL_JAVA_HOME:-${JAVA_HOME:-}}"
  [ -n "$JAVA_HOME" ] && export PATH="$JAVA_HOME/bin:$PATH"
  local major
  major=$(java -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java.specification.version = //p')
  case "$major" in
    17|21) ;;
    *) echo "SeaTunnel 3.1.0 is tested here on Java 17 and 21, found '${major:-none}': set SEATUNNEL_JAVA_HOME in .env." >&2
       exit 1 ;;
  esac
  # Engine settings with checkpoints on durable disk (see seatunnel/engine.yaml.template).
  mkdir -p data/seatunnel/checkpoints
  sed "s|@CHECKPOINT_DIR@|$PWD/data/seatunnel/checkpoints|" seatunnel/engine.yaml.template > out/seatunnel-engine.yaml
  export SEATUNNEL_CONFIG="$PWD/out/seatunnel-engine.yaml"
}

# The SeaTunnel engine (Zeta) as a long-running server, for the CDC sync; its REST API answers on :8080.
start_engine() {
  curl -sf localhost:8080/overview > /dev/null 2>&1 && return 0
  # UTC, like the batch copy: the sink binds dates and timestamps in the JVM's time zone.
  JAVA_OPTS="-Duser.timezone=UTC" "$SEATUNNEL_HOME/bin/seatunnel-cluster.sh" -d > /dev/null
  for _ in $(seq 60); do curl -sf localhost:8080/overview > /dev/null 2>&1 && return 0; sleep 2; done
  echo "the SeaTunnel engine didn't start, see $SEATUNNEL_HOME/logs/" >&2; exit 1
}
# One sync per tenant database, each with its own name and its own range of MariaDB replica ids.
CDC_JOB_NAME=fineract-cdc-sync-$DB
CDC_SERVER_IDS="$(( 5400 + $(cksum <<< "$DB" | cut -d' ' -f1) % 400 * 10 ))-$(( 5404 + $(cksum <<< "$DB" | cut -d' ' -f1) % 400 * 10 ))"
# The id of the CDC job that ran last, kept so a resume restores that job and not some other checkpoint.
CDC_JOB_FILE=$OUT/cdc-job-id
# Id of the running CDC job (empty if none); found by name, since a job restored from a checkpoint gets a new id.
# Both print nothing (and succeed) when the engine is down or doesn't know the job.
cdc_running_job() {
  { curl -sf localhost:8080/running-jobs 2>/dev/null || echo '[]'; } | python3 -c \
    'import json, sys; print(next((j["jobId"] for j in json.load(sys.stdin) if j.get("jobName") == sys.argv[1]), ""))' \
    "$CDC_JOB_NAME"
}
# Every column of the Fineract database, to notice a schema change during the CDC sync.
schema_columns() {
  maria -e "SELECT table_name, column_name, column_type, is_nullable FROM information_schema.columns
    WHERE table_schema = DATABASE()" | LC_ALL=C sort
}
job_status() {
  { curl -sf "localhost:8080/job-info/$1" 2>/dev/null || echo '{}'; } | python3 -c \
    'import json, sys; print((json.load(sys.stdin) or {}).get("jobStatus", ""))'
}

# The values Spring Batch's MariaDB sequence tables hold, for sql/after_copy.sql.
reset_sequences() {
  local job exe stp
  read -r job exe stp < <(maria -e "SELECT (SELECT ID FROM BATCH_JOB_SEQ), (SELECT ID FROM BATCH_JOB_EXECUTION_SEQ), (SELECT ID FROM BATCH_STEP_EXECUTION_SEQ)")
  pg -v batch_job_seq="$job" -v batch_job_execution_seq="$exe" -v batch_step_execution_seq="$stp" < sql/after_copy.sql > /dev/null
}

# Empty the Liquibase-created target and create the user datatables the way Fineract does (owned by its account).
prepare_target() {
  pg < sql/prepare_target.sql
  python3 -I scripts/gen_datatables_ddl.py --database "$DB" --out "$OUT/datatables.sql" > /dev/null
  grep '^DROP TABLE' "$OUT/datatables.sql" | pg > /dev/null
  pg_app < "$OUT/datatables.sql"
}

# An empty Fineract schema on MariaDB in a new database $1 (the release's own Liquibase, with a throw-away
# tenant store): the target of a rollback, or the stock install that find_edited_reports.sh compares with.
fresh_mariadb_schema() {
  local target=$1 store=${1}_tenants_tmp log=${2:-out/liquibase-$1.log}
  maria -e "CREATE DATABASE \`$target\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
            CREATE DATABASE \`$store\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
  ROLLBACK_TENANT_STORE=$store ROLLBACK_DATABASE=$target docker compose up fineract-mariadb-schema > "$log" 2>&1
  grep -q 'exited with code 0' "$log" || { echo "FAILED, see $log" >&2; exit 1; }
  maria -e "DROP DATABASE \`$store\`"
}

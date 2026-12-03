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
mkdir -p out

# psql as the superuser (needed for session_replication_role and for dropping leftovers), and as Fineract's account.
pg() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1 "$@"; }
pg_app() { docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGOPTIONS="-c client_min_messages=warning" poc-postgres psql -U fineract -d "$DB" -X -q -v ON_ERROR_STOP=1 "$@"; }
maria() { docker exec -i -e MYSQL_PWD="$MARIADB_ROOT_PASSWORD" poc-mariadb mariadb -uroot -N -B "$DB" "$@"; }
step() { printf '%-46s' "$1"; }
took() { echo "$(( $(date +%s) - $1 ))s"; }

fineract_on_mariadb_stopped() {
  if docker ps --format '{{.Names}}' | grep -q '^poc-fineract-mariadb$'; then
    echo "Fineract is still running on MariaDB: stop it first (docker compose stop fineract-mariadb)." >&2
    exit 1
  fi
}

# SeaTunnel 3.1.0's engine needs Java 17 or 21 (Java 23 and later drop Subject.getSubject, which it uses).
# bin/seatunnel.sh runs the first "java" on PATH, so the chosen one goes first.
seatunnel_java() {
  export JAVA_HOME="${SEATUNNEL_JAVA_HOME:-${JAVA_HOME:-}}"
  [ -n "$JAVA_HOME" ] && export PATH="$JAVA_HOME/bin:$PATH"
  local major
  major=$(java -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java.specification.version = //p')
  if [ -z "$major" ] || [ "$major" -gt 21 ]; then
    echo "SeaTunnel 3.1.0 needs Java 17 or 21, found '${major:-none}': set SEATUNNEL_JAVA_HOME in .env." >&2
    exit 1
  fi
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
CDC_JOB_NAME=fineract-cdc-sync
# Id of the running CDC job (empty if none); found by name, since a job restored from a checkpoint gets a new id.
# Both print nothing (and succeed) when the engine is down or doesn't know the job.
cdc_running_job() {
  { curl -sf localhost:8080/running-jobs 2>/dev/null || echo '[]'; } | python3 -c \
    'import json, sys; print(next((j["jobId"] for j in json.load(sys.stdin) if j.get("jobName") == sys.argv[1]), ""))' \
    "$CDC_JOB_NAME"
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
  python3 -I scripts/gen_datatables_ddl.py --database "$DB" > /dev/null
  grep '^DROP TABLE' out/datatables.sql | pg > /dev/null
  pg_app < out/datatables.sql
}

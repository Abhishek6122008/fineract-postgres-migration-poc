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
# Phase 3b: finish a CDC sync (scripts/cdc_start.sh) in the maintenance window.
# Every Fineract instance writing to MariaDB must be stopped first; this is the part that needs downtime.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
seatunnel_java
fineract_on_mariadb_stopped
JOB_ID=$(cdc_running_job)
[ -n "$JOB_ID" ] || { echo "FAILED: the CDC sync is not running (scripts/cdc_resume.sh starts it again)." >&2; exit 1; }

all=$(date +%s)
t=$(date +%s); step "1. no schema change since the start"
# The job only follows the tables and columns that existed when it started: a datatable or column added later
# isn't copied.
now=$(maria -e "SELECT registered_table_name FROM x_registered_table" | LC_ALL=C sort)
was=$(sed -n 's/^CREATE TABLE "\([^"]*\)".*/\1/p' out/datatables.sql | LC_ALL=C sort)
if [ "$now" != "$was" ]; then
  echo "FAILED: datatables changed during the sync (now: $(echo $now)); start the sync again." >&2
  exit 1
fi
if ! schema_columns | diff -q out/cdc-columns-at-start.tsv - > /dev/null; then
  echo "FAILED: columns changed during the sync (diff out/cdc-columns-at-start.tsv with the source); start the sync again." >&2
  exit 1
fi
took "$t"

t=$(date +%s); step "2. wait until PostgreSQL has caught up"
# A value written on MariaDB now arrives on PostgreSQL after every change written before it.
mark="cutover-$(date +%s%N)"
maria -e "UPDATE cdc_heartbeat.cdc_marker SET value = '$mark', written_at = UTC_TIMESTAMP(6) WHERE id = 1"
for _ in $(seq 600); do
  [ "$(pg -Atc "SELECT value FROM cdc_marker WHERE id = 1")" = "$mark" ] && break
  sleep 1
done
[ "$(pg -Atc "SELECT value FROM cdc_marker WHERE id = 1")" = "$mark" ] || { echo "FAILED: not caught up after 10 minutes." >&2; exit 1; }
took "$t"

t=$(date +%s); step "3. stop the sync with a savepoint"
# The savepoint writes out everything the job has read, then stops it.
"$SEATUNNEL_HOME/bin/seatunnel.sh" -s "$JOB_ID" > out/cdc-stop.log 2>&1 || { echo "FAILED, see out/cdc-stop.log"; exit 1; }
for _ in $(seq 120); do
  case "$(job_status "$JOB_ID")" in SAVEPOINT_DONE|FAILED|FINISHED|CANCELED) break ;; esac
  sleep 1
done
took "$t"; status=$(job_status "$JOB_ID"); echo "     job $JOB_ID: $status"
# Only a savepoint guarantees everything read was written; anything else could leave the sync still writing.
if [ "$status" != SAVEPOINT_DONE ] || [ -n "$(cdc_running_job)" ]; then
  echo "FAILED: the sync did not stop with a savepoint (status '$status'); nothing was changed on PostgreSQL yet." >&2
  echo "        See out/cdc-stop.log. Start Fineract on MariaDB again, or resume the sync (scripts/cdc_resume.sh) and retry." >&2
  exit 1
fi
# From here on the sync is stopped. If a later step fails, don't resume the sync: fix the cause and run
# steps 4 to 9 again by hand (they start from what is on MariaDB, which is stopped).

t=$(date +%s); step "4. copy the tables without a key again"
if [ -s out/cdc-recopy-tables.txt ]; then
  pg -c "TRUNCATE $(tr '[:upper:]' '[:lower:]' < out/cdc-recopy-tables.txt | paste -sd, -)"
  python3 -I scripts/gen_seatunnel_job.py --database "$DB" --tables out/cdc-recopy-tables.txt --out seatunnel/recopy.conf > /dev/null
  "$SEATUNNEL_HOME/bin/seatunnel.sh" --config seatunnel/recopy.conf > out/cdc-recopy.log 2>&1 \
    || { echo "FAILED, see out/cdc-recopy.log"; exit 1; }
fi
took "$t"

t=$(date +%s); step "5. large-object tables are still empty"
while read -r table; do
  [ -z "$table" ] && continue
  n=$(maria -e "SELECT COUNT(*) FROM \`$table\`")
  [ "$n" = 0 ] || { echo "FAILED: $table has $n rows, which SeaTunnel can't write to PostgreSQL." >&2; exit 1; }
done < out/cdc-must-be-empty.txt
took "$t"

t=$(date +%s); step "6. reset sequences"; reset_sequences; took "$t"
t=$(date +%s); step "7. restore PostgreSQL report SQL"; restore_report_sql; took "$t"
t=$(date +%s); step "8. copy the tenant store settings"; python3 -I scripts/copy_tenant_store.py > out/tenant-store.log; took "$t"
grep -v '^copied' out/tenant-store.log | sed 's/^/     /' || true
t=$(date +%s); step "9. remove the heartbeat table"; pg -c 'DROP TABLE IF EXISTS cdc_marker'; took "$t"
echo "total: $(took "$all")   next: snapshot both sides, compare.py --report, then sql/quiet_target.sql"

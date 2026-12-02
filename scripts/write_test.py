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
"""Check that Fineract can do new work on the copied PostgreSQL database.

Creates a client, takes a loan through apply, approve, disburse and a repayment (with journal entries),
deposits into a savings account, adds a row to a copied datatable, and creates a new datatable with a row.
Every insert takes its id from a sequence that the copy had to move past the copied ids, so a missed
sequence shows up as a duplicate key error. Afterwards it checks that the new ids follow the copied ones
and that debits still equal credits.

Usage: write_test.py [--target https://localhost:8444] [--database fineract_default]
Run it against the copy only, after compare_api.py (it changes the data).
"""

import argparse
import base64
import datetime
import json
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CTX = ssl._create_unverified_context()
FMT = {"locale": "en", "dateFormat": "dd MMMM yyyy"}
TABLES = ["m_client", "m_loan", "m_loan_transaction", "m_savings_account_transaction", "acc_gl_journal_entry",
          "m_portfolio_command_source", '"m_loan_YGBJQ"']


def env():
    vals = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, _, v = line.partition("=")
            vals[k.strip()] = v.strip()
    return vals


class Api:
    def __init__(self, base):
        self.base = base + "/fineract-provider/api/v1/"
        self.auth = "Basic " + base64.b64encode(b"mifos:password").decode()

    def call(self, method, path, body=None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": self.auth, "Fineract-Platform-TenantId": "default",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, context=CTX, timeout=120) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", default="https://localhost:8444")
    p.add_argument("--database", default="fineract_default")
    p.add_argument("--product", type=int, default=77, help="an active loan product with cash-based accounting")
    p.add_argument("--savings", type=int, default=6, help="an active savings account")
    a = p.parse_args()
    e = env()
    api = Api(a.target)

    def pg(sql):
        return subprocess.run(["docker", "exec", "-e", f"PGPASSWORD={e['POSTGRES_PASSWORD']}", "poc-postgres", "psql",
                               "-U", "postgres", "-d", a.database, "-Atc", sql],
                              capture_output=True, text=True, check=True).stdout.split()

    before = dict(zip(TABLES, pg(" UNION ALL ".join(f"SELECT COALESCE(MAX(id), 0) FROM {t}" for t in TABLES))))
    today = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %B %Y")  # the tenant's time zone
    failed = 0

    def step(name, method, path, body=None, expect_ok=True):
        nonlocal failed
        status, res = api.call(method, path, body)
        ok = status < 400
        if ok != expect_ok:
            failed += 1
        msg = "" if ok else " " + "; ".join(
            x.get("developerMessage", "") for x in (res or {}).get("errors", [])) or (res or {}).get("developerMessage", "")
        tag = "OK  " if ok == expect_ok else "FAIL"
        print(f"{tag} {name}: HTTP {status}{(' id ' + str(res.get('resourceId'))) if ok and isinstance(res, dict) and res.get('resourceId') else ''}{msg[:200]}")
        return res if ok else None

    client = step("create a client", "POST", "clients", {
        "officeId": 1, "legalFormId": 1, "firstname": "After", "lastname": "Migration", "active": True,
        "activationDate": today, **FMT})
    if not client:
        sys.exit(1)
    cid = client["clientId"]

    _, t = api.call("GET", f"loans/template?templateType=individual&clientId={cid}&productId={a.product}")
    loan = step("apply for a loan", "POST", "loans", {
        "clientId": cid, "productId": a.product, "loanType": "individual", "principal": t["principal"],
        "loanTermFrequency": t["termFrequency"], "loanTermFrequencyType": t["termPeriodFrequencyType"]["id"],
        "numberOfRepayments": t["numberOfRepayments"], "repaymentEvery": t["repaymentEvery"],
        "repaymentFrequencyType": t["repaymentFrequencyType"]["id"], "interestRatePerPeriod": t["interestRatePerPeriod"],
        "amortizationType": t["amortizationType"]["id"], "interestType": t["interestType"]["id"],
        "interestCalculationPeriodType": t["interestCalculationPeriodType"]["id"],
        "transactionProcessingStrategyCode": t["transactionProcessingStrategyCode"],
        "expectedDisbursementDate": today, "submittedOnDate": today, **FMT})
    if loan:
        lid = loan["loanId"]
        step("approve the loan", "POST", f"loans/{lid}?command=approve", {"approvedOnDate": today, **FMT})
        step("disburse the loan", "POST", f"loans/{lid}?command=disburse",
             {"actualDisbursementDate": today, "transactionAmount": t["principal"], "paymentTypeId": 1, **FMT})
        step("repay 100", "POST", f"loans/{lid}/transactions?command=repayment",
             {"transactionDate": today, "transactionAmount": 100, "paymentTypeId": 1, **FMT})
        step("add a row to the copied datatable m_loan_YGBJQ", "POST", f"datatables/m_loan_YGBJQ/{lid}", {
            "itsAString": "moved", "itsANumber": 7, "itsABoolean": True, "itsADate": today, "itsADecimal": 1.5,
            "itsAText": "written on PostgreSQL", "TST_TST_TST_cd_itsADropdown": 36, **FMT})
        # The dropdown column points at code "TST_TST_TST", stored as "tst_tst_tst": MariaDB matches it
        # because it compares text case-insensitively, PostgreSQL doesn't, so the dropdown offers no choices.
        _, dt = api.call("GET", "datatables/m_loan_YGBJQ")
        choices = [c.get("columnValues") for c in dt["columnHeaderData"] if c["columnName"].endswith("_cd_itsADropdown")]
        print(f"     dropdown choices offered: {choices[0]} (2 on MariaDB, see the README)")

    step("deposit 50 into savings account", "POST", f"savingsaccounts/{a.savings}/transactions?command=deposit",
         {"transactionDate": today, "transactionAmount": 50, "paymentTypeId": 1, **FMT})
    if api.call("GET", "datatables/dt_poc_after_move")[0] == 200:
        print("     dt_poc_after_move exists from an earlier run, reusing it")
    if api.call("GET", "datatables/dt_poc_after_move")[0] == 200 or step("create a new datatable dt_poc_after_move", "POST", "datatables", {
            "datatableName": "dt_poc_after_move", "apptableName": "m_client", "entitySubType": "Person", "multiRow": True,
            "columns": [{"name": "remark", "type": "String", "length": 50, "mandatory": False},
                        {"name": "amount", "type": "Decimal", "mandatory": False}]}):
        step("add a row to it", "POST", f"datatables/dt_poc_after_move/{cid}", {"remark": "ok", "amount": 2.5, "locale": "en"})
        _, rows = api.call("GET", f"datatables/dt_poc_after_move/{cid}")
        print(f"     read back: {rows}")
        # Remove it again (also tests deleting on PostgreSQL), so a later copy into this database starts clean.
        for owner in pg("SELECT DISTINCT client_id FROM dt_poc_after_move"):  # this run's and earlier runs'
            step(f"delete its rows for client {owner}", "DELETE", f"datatables/dt_poc_after_move/{owner}")
        step("delete the new datatable", "DELETE", "datatables/dt_poc_after_move")

    after = dict(zip(TABLES, pg(" UNION ALL ".join(f"SELECT COALESCE(MAX(id), 0) FROM {t}" for t in TABLES))))
    print("new ids follow the copied ones:")
    for table in TABLES:
        grew = int(after[table]) > int(before[table])
        print(f"     {table:32} {before[table]:>6} -> {after[table]:<6} {'' if grew else '(no new row)'}")
    # Only the new entries: the copied ones are already checked against the source by compare.py
    # (the seeded source itself is 4.22 out of balance on a few EUR loan transactions, and so is the copy).
    debit, credit = pg(f"SELECT COALESCE(SUM(amount) FILTER (WHERE type_enum = 2), 0), "
                       f"COALESCE(SUM(amount) FILTER (WHERE type_enum = 1), 0) FROM acc_gl_journal_entry "
                       f"WHERE id > {before['acc_gl_journal_entry']}")[0].split("|")
    balanced = debit == credit
    failed += not balanced
    print(f"{'OK  ' if balanced else 'FAIL'} new journal entries balance: debits {debit} = credits {credit}")
    print("RESULT:", "the copy takes new work" if not failed else f"{failed} steps failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

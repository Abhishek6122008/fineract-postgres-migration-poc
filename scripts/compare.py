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
"""Compare two snapshots taken by snapshot.py (source before the copy, target after it).

Prints one line per check and every difference, and exits non-zero if anything differs.
Tables that are deliberately not copied are left out of the row counts.
"""

import argparse
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOT_COPIED = {"databasechangelog", "databasechangeloglock",
              "batch_job_seq", "batch_job_execution_seq", "batch_step_execution_seq"}


def read(path, skip_not_copied=True):
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = [line.split("\t") for line in lines[1:]]
    return [r for r in rows if not (skip_not_copied and r[0] in NOT_COPIED)]


def num(v):
    return None if v == "null" else Decimal(v)


def same(a, b):
    """Values equal as numbers when both are numbers, otherwise as text."""
    try:
        return num(a) == num(b)
    except Exception:
        return a == b


def compare_keyed(name, src, dst, key_cols):
    s = {tuple(r[:key_cols]): r[key_cols:] for r in src}
    d = {tuple(r[:key_cols]): r[key_cols:] for r in dst}
    problems = []
    for k in sorted(set(s) | set(d)):
        if k not in d:
            problems.append(f"missing in target: {k}")
        elif k not in s:
            problems.append(f"only in target: {k} {d[k]}")
        elif len(s[k]) != len(d[k]) or not all(same(x, y) for x, y in zip(s[k], d[k])):
            problems.append(f"differs: {k} source={s[k]} target={d[k]}")
    print(f"{'OK  ' if not problems else 'FAIL'} {name}: {len(s)} compared, {len(problems)} differences")
    for p in problems[:25]:
        print("       " + p)
    return not problems


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("target")
    a = p.parse_args()
    src, dst = ROOT / a.source, ROOT / a.target

    ok = True
    ok &= compare_keyed("row counts per table", read(src / "row_counts.tsv"), read(dst / "row_counts.tsv"), 1)
    ok &= compare_keyed("sum of every decimal column", read(src / "decimal_sums.tsv"), read(dst / "decimal_sums.tsv"), 2)
    if (src / "date_sums.tsv").exists():
        ok &= compare_keyed("every date/time column (count, sum in UTC)",
                            read(src / "date_sums.tsv"), read(dst / "date_sums.tsv"), 2)
    for name, file in [("trial balance per GL account", "trial_balance.tsv"),
                       ("loan balances", "loans.tsv"), ("savings balances", "savings.tsv")]:
        if (src / file).exists():
            ok &= compare_keyed(name, read(src / file, False), read(dst / file, False),
                                2 if file == "trial_balance.tsv" else 1)
    print("RESULT:", "everything matches" if ok else "DIFFERENCES FOUND")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

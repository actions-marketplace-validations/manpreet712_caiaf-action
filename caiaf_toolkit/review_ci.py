# SPDX-License-Identifier: Apache-2.0
# Adapted from CAIAF Toolkit v1.1.0. Omitted CLI and unrelated reports.
from . import caiaf

PLAN_FIELDS = "cycle resource position participants".split()


def read_plan(path):
    plan = {}
    for row in caiaf.rows(path, PLAN_FIELDS):
        cycle = row["cycle"]
        position, size = int(row["position"]), int(row["participants"])
        if cycle in plan or not 1 < position < size:
            raise ValueError("invalid plan")
        if row["position"] != str(position) or row["participants"] != str(size):
            raise ValueError("expected decimal counts")
        plan[cycle] = (row["resource"], row["position"], size)
    if not plan:
        raise ValueError("empty plan")
    return plan

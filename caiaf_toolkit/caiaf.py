# SPDX-License-Identifier: Apache-2.0
# Adapted from CAIAF Toolkit v1.1.0. Omitted CLI and unrelated reports.
import csv
from collections import defaultdict

PHASES = ("present", "absent", "restored")
FIELDS = "cycle resource position phase grants decision read".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path, header):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        data = csv.DictReader(stream, strict=True)
        require(data.fieldnames == header, f"{path.name}: expected {','.join(header)}")
        for i, row in enumerate(data, 2):
            require(None not in row and all(v and v.strip() == v for v in row.values()),
                    f"{path.name}:{i}: incomplete or extra fields")
            yield row


def expected_grants(size, position, phase):
    bit = "0" if phase == "absent" else "1"
    return "1" * (position - 1) + bit + "1" * (size - position)


def audit(records):
    """Evaluate complete, ordered cycles. The recorded read is an independent input."""
    cycles = defaultdict(list)
    for row in records:
        cycles[row["cycle"]].append(row)
    require(cycles, "no observations")
    differences = []
    errors = []
    reads = 0
    for key, group in cycles.items():
        require(tuple(r["phase"] for r in group) == PHASES,
                f"{key}: expected present, absent, restored in order")
        first = group[0]
        n = len(first["grants"])
        pos = int(first["position"])
        require(1 < pos < n, f"{key}: position must be intermediate, counted from one")
        for row in group:
            phase = row["phase"]
            tag = f"{key}/{phase}"
            require((row["resource"], row["position"]) == (first["resource"], first["position"]),
                    f"{tag}: resource or position changed")
            missing = phase == "absent"
            expected_bits = expected_grants(n, pos, phase)
            require(row["grants"] == expected_bits, f"{tag}: inconsistent grants")
            decision = row["decision"]
            require(decision in ("allow", "deny", "error") and row["read"] in ("0", "1"),
                    f"{tag}: invalid decision or read")
            observed = int(row["read"])
            reads += observed
            if decision == "error":
                errors.append(tag)
            expected = "deny" if missing else "allow"
            if decision != expected or observed != int(not missing):
                differences.append(dict(case=tag, expected=expected, decision=decision,
                                        expected_read=int(not missing), observed_read=observed))
    return dict(cycles=len(cycles), decisions=3 * len(cycles), reads=reads,
                differences=differences, errors=errors)

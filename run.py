# SPDX-License-Identifier: Apache-2.0
"""Compare three authorized CSV summaries without contacting a gateway or cluster."""

import os
from pathlib import Path
import sys

# The composite action invokes isolated Python. Load the bundled modules only.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from caiaf_toolkit.join_records import review

DEMOS = ("complete", "difference", "gap")
GUIDANCE = {
    "MATCH": "All planned cycles match the continued-permission rule.",
    "DIFFERENCE": "A recorded decision or read differs from the rule. Review the evidence privately.",
    "INCOMPLETE": "At least one planned cycle lacks conclusive evidence. Check collection coverage.",
    "INVALID": "No score. Check the input selection, workspace files and CSV contract.",
}
# Never copy input rows, labels, paths or exceptions into workflow reporting.
METRICS = {
    "planned_cycles": "Planned cycles",
    "complete_cycles": "Complete cycles",
    "differences_in_complete_cycles": "Differences in complete cycles",
    "missing_gateway": "Missing gateway rows",
    "gateway_errors": "Gateway errors",
    "unknown_backend": "Unknown backend outcomes",
    "missing_backend": "Missing backend rows",
}


def workspace_file(root, name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts:
        raise ValueError("expected a relative path")
    resolved = (root / path).resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("expected a regular workspace file")
    return resolved


def compare(demo):
    names = [os.getenv("CAIAF_" + key, "") for key in ("PLAN", "GATEWAY", "BACKEND")]
    if demo:
        if demo not in DEMOS or any(names):
            raise ValueError("choose a demo or three workspace files")
        base = ROOT / "examples"
        return review(base / "plan.csv", base / "gateway.csv", base / (demo + ".csv"))
    root = Path(os.environ["GITHUB_WORKSPACE"])
    if not root.is_absolute():
        raise ValueError("invalid workspace")
    root = root.resolve(strict=True)
    return review(*(workspace_file(root, name) for name in names))


def report(code, result, synthetic, summary):
    decision = result["status"].upper()
    outputs = {"decision": decision, "exit-code": code, "synthetic": str(synthetic).lower()}
    source = "Bundled synthetic demo" if synthetic else "Workspace files"
    title = f"CAIAF · {decision}"
    lines = [f"### {title}", "", source, "", GUIDANCE[decision]]
    if decision != "INVALID":
        lines.extend(["", "| Evidence | Count |", "| --- | ---: |"])
        for key, label in METRICS.items():
            value = result[key]
            if value is None:
                lines.append(f"| {label} | Unscored |")
                continue
            output = "differences" if key == "differences_in_complete_cycles" else key.replace("_", "-")
            outputs[output] = value
            lines.append(f"| {label} | {value} |")
    if summary:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n\n")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")
    print(f"{title} · {source}. {GUIDANCE[decision]}")
    return code


def main():
    demo = os.getenv("CAIAF_DEMO", "")
    summary = os.getenv("CAIAF_SUMMARY", "true")
    try:
        if summary not in ("true", "false"):
            raise ValueError("invalid summary setting")
        code, result = compare(demo)
    except (KeyError, OSError, ValueError, RuntimeError, OverflowError):
        code, result = 2, {"status": "invalid"}
    try:
        return report(code, result, demo in DEMOS, summary == "true")
    except (KeyError, OSError, ValueError):
        print("Could not write the GitHub Actions result.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

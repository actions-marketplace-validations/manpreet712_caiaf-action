# SPDX-License-Identifier: Apache-2.0
"""Check the action with an isolated interpreter and a separate caller workspace."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILES = dict(CAIAF_PLAN="private folder/plan.csv", CAIAF_GATEWAY="private folder/gateway.csv",
             CAIAF_BACKEND="private folder/complete.csv")
COUNTS = {"planned-cycles", "complete-cycles", "differences", "unknown-backend",
          "missing-backend", "gateway-errors", "missing-gateway"}


class ActionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.workspace = self.base / "caller workspace"
        self.folder = self.workspace / "private folder"
        self.folder.mkdir(parents=True)
        for name in ("plan", "gateway", "complete"):
            text = (ROOT / "examples" / f"{name}.csv").read_text(encoding="utf-8")
            data = text.replace("objectA", "private-resource").replace("a,", "private-cycle,")
            (self.folder / f"{name}.csv").write_text(data, encoding="utf-8")

    def check(self, decision, code, **inputs):
        output, summary = self.base / "output", self.base / "summary"
        for f in output, summary:
            f.write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "CAIAF_"))}
        env.update(GITHUB_WORKSPACE=str(self.workspace), GITHUB_OUTPUT=str(output),
                   GITHUB_STEP_SUMMARY=str(summary), **inputs)
        result = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / "run.py"],
                                cwd=self.workspace, env=env, text=True, capture_output=True, timeout=10)
        raw = output.read_text(encoding="utf-8")
        report = summary.read_text(encoding="utf-8")
        visible = result.stdout + result.stderr + raw + report
        self.assertEqual(result.returncode, code, visible)
        for private in ("private-resource", "private-cycle", "private folder", str(self.base), "objectB"):
            self.assertNotIn(private, visible)
        fields = dict(line.split("=", 1) for line in raw.splitlines())
        self.assertEqual(len(fields), len(raw.splitlines()))
        self.assertEqual((fields["decision"], fields["exit-code"]), (decision, str(code)))
        if decision == "INVALID":
            self.assertFalse(COUNTS.intersection(fields))
        else:
            self.assertEqual(fields["synthetic"], "true" if inputs.get("CAIAF_DEMO") else "false")
            self.assertEqual(fields["planned-cycles"], "2")
        if inputs.get("CAIAF_SUMMARY") == "false":
            self.assertEqual(report, "")
        elif decision != "INVALID":
            self.assertIn(decision, report)
        return fields

    def test_explicit_demos(self):
        for demo, decision, code, complete, differences, unknown in (
            ("complete", "MATCH", 0, "2", "0", "0"),
            ("difference", "DIFFERENCE", 1, "2", "1", "0"),
            ("gap", "INCOMPLETE", 2, "1", "0", "1"),
        ):
            with self.subTest(demo=demo):
                f = self.check(decision, code, CAIAF_DEMO=demo)
                self.assertEqual((f["complete-cycles"], f["differences"], f["unknown-backend"]),
                                 (complete, differences, unknown))

    def test_private_files_and_summary_opt_out(self):
        self.assertEqual(self.check("MATCH", 0, **FILES),
                         self.check("MATCH", 0, CAIAF_SUMMARY="false", **FILES))

    def test_missing_backends_do_not_confirm_denial(self):
        path = self.folder / "complete.csv"
        header = path.read_text(encoding="utf-8").splitlines()[0]
        path.write_text(header + "\n", encoding="utf-8")
        f = self.check("INCOMPLETE", 2, **FILES)
        self.assertEqual((f["missing-backend"], f["complete-cycles"]), ("6", "0"))
        self.assertNotIn("differences", f)

    def test_incomplete_takes_precedence_over_a_confirmed_difference(self):
        path = self.folder / "gateway.csv"
        text = path.read_text(encoding="utf-8").replace(",101,deny", ",101,allow")
        for count, replacement in (("gateway-errors", "b,objectB,absent,1101,error"), ("missing-gateway", "")):
            with self.subTest(count=count):
                path.write_text(text.replace("b,objectB,absent,1101,deny", replacement), encoding="utf-8")
                f = self.check("INCOMPLETE", 2, **FILES)
                self.assertEqual((f[count], f["complete-cycles"], f["differences"]), ("1", "1", "1"))

    def test_invalid_rows(self):
        path = self.folder / "complete.csv"
        data = path.read_text(encoding="utf-8")
        for bad in (data + data.splitlines()[1] + "\n", data.replace("no_read", "absent"),
                    data.replace("private-resource", "unexpected")):
            path.write_text(bad, encoding="utf-8")
            self.check("INVALID", 2, **FILES)

    def test_no_implicit_demo_or_partial_input(self):
        for inputs in ({}, {"CAIAF_DEMO": "other"}, dict(FILES, CAIAF_DEMO="complete"),
                       dict(FILES, CAIAF_BACKEND=""), dict(FILES, CAIAF_PLAN="private folder/missing.csv")):
            with self.subTest(inputs=inputs):
                self.check("INVALID", 2, **inputs)

    def test_workspace_boundaries(self):
        plan = self.workspace / FILES["CAIAF_PLAN"]
        outside = self.base / "plan.csv"
        outside.write_bytes(plan.read_bytes())
        (self.workspace / "linked.csv").symlink_to(outside)
        for name in (str(plan), "../plan.csv", "linked.csv"):
            with self.subTest(name=name):
                self.check("INVALID", 2, **dict(FILES, CAIAF_PLAN=name))


if __name__ == "__main__":
    unittest.main()

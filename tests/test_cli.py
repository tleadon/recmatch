# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

import contextlib
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import recmatch
from recmatch.cli import (EXIT_FILE_ERROR, EXIT_OK, EXIT_UNMATCHED,
                          EXIT_USAGE, main)

LEFT = """id,name,dob
L1,Søren Eriksen,1970-05-17
L2,Priya Anne Chowdhury,2001-11-02
L3,Wei Nakamura,1955-08-30
"""

RIGHT = """id,first,last,born
R1,Priya,CHOWDHURY,02/11/2001
R2,Soren,Eriksen,17 May 1970
"""


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.left = self.dir / "left.csv"
        self.right = self.dir / "right.csv"
        self.left.write_text(LEFT, encoding="utf-8")
        self.right.write_text(RIGHT, encoding="utf-8")
        self.columns = ["--right-name", "first,last", "--right-date", "born"]

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([str(a) for a in args])
            except SystemExit as exc:       # argparse exits on --help, errors
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_csv_output(self):
        code, out, err = self.run_main(self.left, self.right, *self.columns)
        self.assertEqual(code, EXIT_OK)
        rows = list(csv.DictReader(io.StringIO(out)))
        self.assertEqual([(r["left_id"], r["right_id"]) for r in rows],
                         [("L1", "R2"), ("L2", "R1")])
        self.assertNotIn("\r", out)
        self.assertIn("2 matched", err)

    def test_json_output_and_unmatched_file(self):
        report = self.dir / "unmatched.json"
        code, out, _ = self.run_main(self.left, self.right, *self.columns,
                                     "--format", "json", "-u", report, "-q")
        self.assertEqual(code, EXIT_OK)
        doc = json.loads(out)
        self.assertEqual(doc["summary"]["matched"], 2)
        self.assertEqual(doc["recmatch_version"], recmatch.__version__)
        unmatched = json.loads(report.read_text(encoding="utf-8"))["unmatched"]
        self.assertEqual([u["id"] for u in unmatched], ["L3"])

    def test_output_file(self):
        target = self.dir / "matches.csv"
        code, out, _ = self.run_main(self.left, self.right, *self.columns,
                                     "-o", target, "-q")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(out, "")
        self.assertTrue(target.read_text(encoding="utf-8").startswith("left_id,"))

    def test_fail_on_unmatched(self):
        code, _, _ = self.run_main(self.left, self.right, *self.columns,
                                   "--fail-on-unmatched", "-q")
        self.assertEqual(code, EXIT_UNMATCHED)

    def test_missing_file(self):
        code, _, err = self.run_main(self.dir / "nope.csv", self.right)
        self.assertEqual(code, EXIT_FILE_ERROR)
        self.assertIn("nope.csv", err)

    def test_missing_column(self):
        code, _, err = self.run_main(self.left, self.right)   # no "name" in RIGHT
        self.assertEqual(code, EXIT_FILE_ERROR)
        self.assertIn("missing column(s): name", err)

    def test_explicit_date_column_must_exist(self):
        code, _, err = self.run_main(self.left, self.right, "--right-name",
                                     "first,last", "--right-date", "dob")
        self.assertEqual(code, EXIT_FILE_ERROR)
        self.assertIn("dob", err)

    def test_bad_threshold_is_usage_error(self):
        code, _, err = self.run_main(self.left, self.right, "-t", "1.5")
        self.assertEqual(code, EXIT_USAGE)
        self.assertIn("between 0 and 1", err)

    def test_version(self):
        code, out, _ = self.run_main("--version")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(out.strip(), f"recmatch {recmatch.__version__}")

    def test_man_page_version_matches(self):
        page = Path(__file__).parent.parent / "docs" / "recmatch.1.rst"
        if not page.exists():      # e.g. tests copied alone into a build dir
            self.skipTest("docs/recmatch.1.rst not available")
        self.assertIn(f":Version: {recmatch.__version__}\n",
                      page.read_text(encoding="utf-8"))

    def test_module_entry_point(self):
        """python3 -m recmatch works, using whichever copy was imported."""
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(recmatch.__file__).parent.parent)
        proc = subprocess.run([sys.executable, "-m", "recmatch", "--help"],
                              capture_output=True, text=True, env=env,
                              check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage: recmatch", proc.stdout)


if __name__ == "__main__":
    unittest.main()

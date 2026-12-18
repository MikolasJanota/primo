"""Regression tests for the scheduling sweep's separate model replays."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "scripts/qualification/lia_bound_lemmas/report.py"


class ReplayAuditTests(unittest.TestCase):
    def test_orders_require_distinct_validation_jobs(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            first = root / "lia-links-2"
            first.mkdir()
            alias = root / "lia-links-4"
            alias.symlink_to(first, target_is_directory=True)
            copy = root / "other" / first.name
            copy.mkdir(parents=True)
            for second in (first, alias, copy):
                with self.subTest(second=second):
                    result = subprocess.run(
                        [
                            sys.executable,
                            REPORT,
                            root / "lia-links-1",
                            first,
                            root / "lia-links-3",
                            second,
                        ],
                        cwd=REPO,
                        env=dict(os.environ, PRIMO_BOUND_SET="bofill"),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("distinct validation job", result.stderr)

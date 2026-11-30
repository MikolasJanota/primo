"""Require complete, matching input/proof work in configurable uM comparisons."""

import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from summarize_um_efficiency import summarize


class EfficiencySummaryTests(unittest.TestCase):
    def analyze(self, transform=lambda rows: rows, *, cases=4, repetitions=3,
                allow_proof_differences=False):
        rows = []
        for case in range(cases):
            for repeat in range(repetitions):
                for variant, seconds in (("baseline", 2), ("handles", 1)):
                    rows.append((f"run/case-{case}/repeat-{repeat}-{variant}/summary.json", {
                        "finished": True, "status": "verified", "checker_git": variant,
                        "case": {"input_sha256": str(case), "native": {"sha256": "native"},
                                 "file": str(case), "logic": "QF_LRA"},
                        "statement_sha256": "statement", "cadical_sha256": "sat",
                        "producer_diagnostic": "Proof: 17 exported / 17 generated steps",
                        "stages": {"producer": {"seconds": seconds, "user_seconds": seconds,
                                                "system_seconds": 0, "peak_rss_kib": 42}},
                    }))
        rows = transform(rows)
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "metadata.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                for name, row in rows:
                    payload = json.dumps(row).encode()
                    member = tarfile.TarInfo(name)
                    member.size = len(payload)
                    stream.addfile(member, io.BytesIO(payload))
            return summarize(archive, ("baseline", "handles"), cases=cases,
                             repetitions=repetitions,
                             allow_proof_differences=allow_proof_differences)

    def test_six_case_single_trial_with_different_proofs(self):
        def transform(rows):
            rows[0][1]["producer_diagnostic"] = "Proof: 18 exported / 18 generated steps"
            return rows
        result = self.analyze(transform, cases=6, repetitions=1, allow_proof_differences=True)
        self.assertEqual(result["verified_replays"], 12)
        self.assertEqual(result["cases"][0]["proof_steps_by_variant"],
                         {"baseline": [[18, 18]], "handles": [[17, 17]]})

    def test_proof_differences_do_not_allow_changed_input(self):
        def transform(rows):
            rows[0][1]["statement_sha256"] = "other"
            return rows
        with self.assertRaisesRegex(ValueError, "input identity"):
            self.analyze(transform, allow_proof_differences=True)

    def test_two_variant_matrix(self):
        result = self.analyze()
        self.assertEqual(result["verified_replays"], 24)
        self.assertEqual(result["handles_geomean_ratio"], 0.5)
        self.assertTrue(all(row["handles_vs_baseline_percent"] == -50
                            for row in result["cases"]))

    def test_missing_trial(self):
        with self.assertRaisesRegex(ValueError, "all 24"):
            self.analyze(lambda rows: rows[:-1])

    def test_duplicate_trial(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.analyze(lambda rows: rows + rows[:1])

    def test_unverified_trial(self):
        def transform(rows):
            rows[0][1]["status"] = "proof_error"
            return rows
        with self.assertRaisesRegex(ValueError, "unverified"):
            self.analyze(transform)

    def test_changed_proof_work(self):
        def transform(rows):
            rows[0][1]["producer_diagnostic"] = "Proof: 18 exported / 18 generated steps"
            return rows
        with self.assertRaisesRegex(ValueError, "proof work differs"):
            self.analyze(transform)

    def test_changed_input(self):
        def transform(rows):
            rows[0][1]["statement_sha256"] = "other"
            return rows
        with self.assertRaisesRegex(ValueError, "input identity"):
            self.analyze(transform)


if __name__ == "__main__":
    unittest.main()

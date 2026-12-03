import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2] / "scripts/summarize_broad_smtlib_census.py"
)
if not SCRIPT.exists():
    SCRIPT = Path(__file__).with_name("summarize_broad_smtlib_census.py")
spec = importlib.util.spec_from_file_location("summary", SCRIPT)
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)


class CensusSummaryTests(unittest.TestCase):
    def fixture(self, root):
        manifest = root / "manifest.json"
        names = [f"non-incremental/QF_UF/family/{i}.smt2" for i in range(3)]
        manifest.write_text(
            json.dumps(
                {
                    "entries": [
                        {"file": name, "logic": "QF_UF", "sha256": str(i)}
                        for i, name in enumerate(names)
                    ]
                }
            )
        )
        campaign = root / "campaign"
        shard = campaign / "shard-0"
        shard.mkdir(parents=True)
        (shard / "metadata.json").write_text(
            json.dumps(
                {
                    "manifest_sha256": summary.hashlib.sha256(
                        manifest.read_bytes()
                    ).hexdigest(),
                    "shards": 1,
                    "shard": 0,
                    "timeout_seconds": 30,
                    "profiles": [{"id": "baseline"}, {"id": "candidate"}],
                }
            )
        )
        rows = []
        for profile in ("baseline", "candidate"):
            for i, name in enumerate(names):
                row = {
                    "file": name,
                    "logic": "QF_UF",
                    "input_sha256": str(i),
                    "profile": profile,
                    "status": "ok",
                    "answers": ["sat"],
                    "exit": 0,
                    "timeout": False,
                    "wall_seconds": 2.0,
                }
                if profile == "baseline" and i == 0:
                    row.update(status="error", exit=7)
                if profile == "candidate" and i == 1:
                    row.update(status="timeout", timeout=True)
                if profile == "candidate" and i == 2:
                    row.update(status="unknown", answers=["unknown"])
                rows.append(row)
        journal = shard / "rows.jsonl"
        journal.write_text("".join(json.dumps(row) + "\n" for row in rows))
        (shard / "summary.json").write_text(json.dumps({"stopped": False}))
        return manifest, campaign, journal

    def test_post_answer_failure_timeout_unknown_and_par2(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, campaign, _ = self.fixture(Path(directory))
            report = summary.summarize(campaign, manifest, 1)
            candidate = report["summary"]["profile/candidate"]
            baseline = report["summary"]["profile/baseline"]
            self.assertEqual(report["status"], "complete")
            self.assertEqual((candidate["solved"], baseline["solved"]), (1, 2))
            self.assertEqual(candidate["par2_sum_seconds"], 122)
            self.assertEqual(baseline["par2_sum_seconds"], 64)
            self.assertEqual(
                len(report["comparisons"]["baseline"]["candidate_only_solved"]), 1
            )
            self.assertEqual(
                len(report["comparisons"]["baseline"]["reference_only_solved"]), 2
            )

    def test_incomplete_snapshots_require_explicit_triage(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, campaign, journal = self.fixture(Path(directory))
            journal.write_bytes(
                journal.read_bytes().rsplit(b"\n", 2)[0] + b'\n{"partial":'
            )
            with self.assertRaises((ValueError, json.JSONDecodeError)):
                summary.summarize(campaign, manifest, 1)
            report = summary.summarize(campaign, manifest, 1, True)
            self.assertEqual(
                (report["status"], report["observed_rows"]), ("incomplete", 5)
            )

    def test_duplicate_rows_and_changed_input_identity_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, campaign, journal = self.fixture(Path(directory))
            original = journal.read_text()
            journal.write_text(original + original.splitlines()[0] + "\n")
            with self.assertRaises(AssertionError):
                summary.summarize(campaign, manifest, 1)
            journal.write_text(
                original.replace('"input_sha256": "0"', '"input_sha256": "changed"')
            )
            with self.assertRaises(AssertionError):
                summary.summarize(campaign, manifest, 1)

    def test_full_matrix_with_trailing_fragment_remains_incomplete(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, campaign, journal = self.fixture(Path(directory))
            with journal.open("ab") as stream:
                stream.write(b'{"partial":')
            report = summary.summarize(campaign, manifest, 1, True)
            self.assertEqual(
                (report["status"], report["observed_rows"]), ("incomplete", 6)
            )
            self.assertEqual(
                report["discarded_trailing_fragment_bytes"], {"shard-0": 11}
            )

    def test_decisive_disagreement_is_visible_and_excluded_from_timing(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, campaign, journal = self.fixture(Path(directory))
            rows = [json.loads(line) for line in journal.read_text().splitlines()]
            rows[0].update(status="ok", exit=0, answers=["unsat"])
            journal.write_text("".join(json.dumps(row) + "\n" for row in rows))
            report = summary.summarize(campaign, manifest, 1)
            comparison = report["comparisons"]["baseline"]
            self.assertEqual(len(comparison["decisive_disagreements"]), 1)
            self.assertEqual(comparison["both_solved_and_agree"], 0)
            self.assertIsNone(comparison["candidate_over_reference_geomean"])
            self.assertEqual(set(report["metadata_sha256"]), {"shard-0"})
            self.assertEqual(
                report["profiles"], [{"id": "baseline"}, {"id": "candidate"}]
            )


if __name__ == "__main__":
    unittest.main()

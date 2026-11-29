from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_parser_production as gate


class ParserProductionTests(unittest.TestCase):
    def test_timeout_prefix_recovered_from_raw_stdout_after_upstream_drops_it(self):
        text = 'sat\n(model (define-fun |unsat\nname| () Bool true))\nunsat\n(error "unfinished'
        status, answers = gate.measurement.answer_status(
            {"stdout": text, "stderr": "", "exit": -9, "timeout": True}
        )
        self.assertEqual((status, answers), ("timeout", []))
        rows = [{"status": status, "answers": answers, "artifact": "case"}]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "case.stdout").write_text(text)
            gate.recover_observed_answers([directory], rows)
        self.assertEqual(rows[0]["observed_answers"], ["sat", "unsat"])
        self.assertIn("stdout_sha256", rows[0])
        # Incomplete output is still inadmissible as a successful timing row.
        self.assertEqual(
            gate.measurement.answer_status(
                {"stdout": text, "stderr": "", "exit": 0, "timeout": False}
            ),
            ("error", []),
        )

    def test_answer_audit_stops_before_whitespace_error_response(self):
        rows = [{"status": "error", "answers": ["sat", "unsat"], "artifact": "case"}]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "case.stdout").write_text(
                'sat\n( error "bad command")\nunsat\n'
            )
            gate.recover_observed_answers([directory], rows)
        self.assertEqual(rows[0]["observed_answers"], ["sat"])

    def test_parent_provenance_uses_actual_shards_in_lexicographic_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            directories = []
            for shard in (0, 1, 10, 2):
                d = Path(temporary) / f"shard-{shard}"
                d.mkdir()
                (d / "metadata.json").write_text(json.dumps({"shard": shard}))
                (d / "rows.jsonl").write_text("")
                directories.append(d)
            identities = gate.parent_file_identities(directories)
        self.assertEqual([p["shard"] for p in identities], [0, 1, 10, 2])
        self.assertEqual(
            [p["directory"] for p in identities],
            ["shard-0", "shard-1", "shard-10", "shard-2"],
        )

    def test_disagreement_uses_query_identity_and_incomplete_prefixes(self):
        rows = [
            {"file": "a", "profile": "one", "answers": ["sat", "unsat"]},
            {"file": "a", "profile": "two", "answers": ["sat", "sat", "unknown"]},
            {"file": "b", "profile": "two", "answers": ["unsat"]},
        ]
        disagreements = gate.answer_disagreements(rows)
        self.assertEqual(len(disagreements), 1)
        self.assertEqual(disagreements[0]["file"], "a")
        self.assertEqual(disagreements[0]["query"], 1)
        self.assertEqual(
            disagreements[0]["answers"], {"unsat": ["one"], "sat": ["two"]}
        )

    def test_all_complete_native_profiles_selected_once_and_reference_excluded(self):
        profiles = ["first", "second", "reference", "failed", "unstable", "unsat"]
        metadata = {
            "profiles": [{"id": p, "reference": p == "reference"} for p in profiles]
        }
        rows = []
        for p in profiles:
            for trial in range(-1, 5):
                rows.append(
                    {
                        "file": "a",
                        "profile": p,
                        "mode": "solve",
                        "transport": "stream",
                        "status": "timeout" if p == "failed" and trial == -1 else "ok",
                        "answers": ["unsat"]
                        if p == "unsat" or (p == "unstable" and trial == 4)
                        else ["sat", "unsat", "sat"],
                        "warmup": trial == -1,
                        "trial": trial,
                        "seconds": 1,
                        "groups": ["all"],
                    }
                )
        self.assertEqual(
            gate.select_sat_profiles(metadata, rows),
            [
                ("a", "first", ("sat", "unsat", "sat")),
                ("a", "second", ("sat", "unsat", "sat")),
            ],
        )
        missing = [r for r in rows if r["trial"] != 2]
        self.assertEqual(gate.select_sat_profiles(metadata, missing), [])


if __name__ == "__main__":
    unittest.main()

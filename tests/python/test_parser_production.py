from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_parser_production as gate


class ParserProductionTests(unittest.TestCase):
    def test_replay_preserves_newlines_in_input_and_provenance(self):
        source = (
            b"(set-logic QF_UF)\r\n"
            b"(declare-fun |p\r\nq| () Bool)\r\n"
            b"(declare-fun |p\nq| () Bool)\r\n"
            b"(assert (distinct |p\r\nq| |p\nq|))\r\n(check-sat)\r\n"
        )
        digest = hashlib.sha256(source).hexdigest()
        args = SimpleNamespace(
            solver="fixture",
            solver_arg=[],
            ref="unused",
            ref_arg=[],
            dolmen="fixture-dolmen",
            timeout=1,
            dolmen_timeout=1,
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "case.smt2"
            path.write_bytes(source)
            metadata = {
                "profiles": [
                    {
                        "id": "native",
                        "binary": {
                            "path": "fixture",
                            "sha256": "binary",
                        },
                    }
                ],
                "entries": [{"file": path.name, "sha256": digest}],
                "manifest_sha256": "manifest",
                "driver_sha256": "driver",
            }
            replay_args = SimpleNamespace(
                inputs=[],
                root=root,
                out=root / "replay",
                shards=1,
                shard=0,
                timeout=1,
                dolmen_timeout=1,
                dolmen=Path("fixture-dolmen"),
            )
            # Use the real scoped writer, scanner and hash bookkeeping, while
            # keeping this a file-only test with no solver processes.
            with (
                patch.dict(gate.os.environ, {"SLURM_JOB_ID": "fixture"}),
                patch.object(gate, "load_runs", return_value=(metadata, [])),
                patch.object(
                    gate,
                    "select_sat_profiles",
                    return_value=[
                        (path.name, "native", ("sat",)),
                    ],
                ),
                patch.object(
                    gate.measurement, "identity", return_value={"sha256": "binary"}
                ),
                patch.object(gate.scoped, "Client") as client,
                patch.object(
                    gate.scoped, "run_command", return_value=("done", 0, "", "", 0)
                ),
            ):
                client.return_value.response.side_effect = [
                    "sat",
                    (
                        "(model (define-fun |p\r\nq| () Bool true) "
                        "(define-fun |p\nq| () Bool false))"
                    ),
                ]
                scoped_validate = gate.scoped.validate

                def validate(text, directory, options, expected_answers):
                    self.assertEqual(text.encode("utf-8"), source)
                    return scoped_validate(text, directory, args, expected_answers)

                with patch.object(gate.scoped, "validate", side_effect=validate):
                    self.assertEqual(gate.replay(replay_args), 0)
                profile = replay_args.out / "profile-0000"
                self.assertEqual((profile / "original.smt2").read_bytes(), source)
                invocation = json.loads((profile / "invocation.json").read_text())
                self.assertEqual(invocation["input_sha256"], digest)
                sent = "\n".join(
                    call.args[0] for call in client.return_value.send.call_args_list
                )
                for name in ("|p\r\nq|", "|p\nq|"):
                    self.assertIn(name, sent)
                    self.assertIn(
                        name.encode(),
                        (profile / "query-0000/context.smt2").read_bytes(),
                    )
                    self.assertIn(
                        name.encode(), (profile / "query-0000/model.rsmt2").read_bytes()
                    )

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

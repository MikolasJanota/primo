import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
module_path = Path(__file__).with_name("broad_smtlib_census.py")
if not module_path.exists():
    module_path = SCRIPTS / "broad_smtlib_census.py"
spec = importlib.util.spec_from_file_location("census", module_path)
census = importlib.util.module_from_spec(spec)
spec.loader.exec_module(census)


class CensusProtocolTests(unittest.TestCase):
    def result(self, output, code=0, timeout=False, stderr=""):
        return {"stdout": output, "stderr": stderr, "exit": code, "timeout": timeout}

    def test_both_solver_and_reference_post_answer_errors_are_not_admitted(self):
        for output in ("sat\n", "success\nsat\n", "unsat\n"):
            status, _ = census.classify(
                self.result(output, 7, stderr="unsupported"), "unknown"
            )
            self.assertEqual(status, "error")
        self.assertEqual(census.classify(self.result("sat\n", -11), "sat")[0], "crash")
        self.assertEqual(
            census.classify(self.result("sat\n", 0, True), "sat")[0], "timeout"
        )

    def test_acknowledgements_and_error_responses(self):
        self.assertEqual(
            census.classify(self.result("success\nsat\nsuccess\n"), "sat"),
            ("ok", ["sat"]),
        )
        self.assertEqual(
            census.classify(self.result('sat\n(error "oops")\n'), "sat")[0], "error"
        )
        self.assertEqual(
            census.classify(self.result("sat\nunsat\n"), "unknown")[0],
            "multiple-query-output",
        )
        self.assertEqual(
            census.classify(self.result("unsat\n"), "sat")[0], "wrong-answer"
        )
        self.assertEqual(census.classify(self.result("unknown\n"), "sat")[0], "unknown")
        for output in ("unknown\nsat\n", "unknown\nunknown\n"):
            self.assertEqual(
                census.classify(self.result(output), "unknown")[0],
                "multiple-query-output",
            )

    @unittest.skipUnless(shutil.which("zstd"), "zstd fixture compressor unavailable")
    def test_freeze_preserves_bytes_and_includes_oversized_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = []
            original = (
                b"(set-info :smt-lib-version 2.6)\r\n(set-info :status sat)\r\n"
                b"(declare-fun |a\r\nb| () Bool)\r\n(assert |a\r\nb|)(check-sat)\r\n"
            )
            for index, logic in enumerate(
                ("QF_UF", "QF_LRA", "QF_LIA", "QF_UFLRA", "QF_UFLIA", "UF")
            ):
                content = (
                    b";" + b"x" * (16 * 1024**2) + b"\r\n" if index == 0 else b""
                ) + original
                buffer = io.BytesIO()
                with tarfile.open(fileobj=buffer, mode="w") as archive:
                    member = tarfile.TarInfo(logic + "/seed.smt2")
                    member.size = len(content)
                    archive.addfile(member, io.BytesIO(content))
                path = root / (logic + ".tar.zst")
                with path.open("wb") as target:
                    subprocess.run(
                        ["zstd", "-q", "-c"],
                        input=buffer.getvalue(),
                        stdout=target,
                        check=True,
                    )
                catalog.append(
                    {
                        "kind": "non-incremental",
                        "logic": logic,
                        "file": path.name,
                        "bytes": path.stat().st_size,
                        "sha256": census.measurement.sha256(path),
                    }
                )
            source = root / "catalog.json"
            source.write_text(json.dumps({"archives": catalog}))
            with mock.patch.dict("os.environ", {"SLURM_JOB_ID": "unit-test"}):
                census.freeze(
                    SimpleNamespace(
                        out=root / "out",
                        catalog=source,
                        archives=root,
                        expected_inputs=6,
                    )
                )
            frozen = json.loads((root / "out/manifest.json").read_text())["entries"]
            self.assertEqual(len(frozen), 6)
            self.assertTrue(any(row["bytes"] > 16 * 1024**2 for row in frozen))
            for row in frozen:
                data = (root / "out/inputs" / row["file"]).read_bytes()
                self.assertTrue(data.endswith(original))
                self.assertEqual(census.hashlib.sha256(data).hexdigest(), row["sha256"])
                self.assertEqual(
                    (row["expected"], row["queries"], row["metadata_error"]),
                    ("sat", None, None),
                )

    def test_header_metadata_stops_before_formula_and_ignores_quoted_decoy(self):
        source = '(set-info :source "(set-info :status unsat)") (set-info :status sat)'
        self.assertEqual(
            census.leading_metadata(source + " (assert (unterminated"), "sat"
        )
        self.assertEqual(
            census.leading_metadata("(assert true)(set-info :status unsat)"), "unknown"
        )

    def test_replay_projection_preserves_provenance_and_rejects_missing_rows(self):
        bridge_path = Path(__file__).with_name("broad_smtlib_replay.py")
        if not bridge_path.exists():
            bridge_path = SCRIPTS / "broad_smtlib_replay.py"
        bridge_spec = importlib.util.spec_from_file_location("bridge", bridge_path)
        bridge = importlib.util.module_from_spec(bridge_spec)
        bridge_spec.loader.exec_module(bridge)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / "inputs"
            inputs.mkdir()
            source = inputs / "case.smt2"
            source.write_bytes(b"(set-info :status sat)(assert true)(check-sat)\r\n")
            digest = census.measurement.sha256(source)
            binary = root / "solver"
            binary.write_bytes(b"identity fixture")
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps({"entries": [{"file": "case.smt2", "sha256": digest}]})
            )
            campaign = root / "campaign"
            shard = campaign / "shard-0"
            shard.mkdir(parents=True)
            profile = {
                "id": "candidate",
                "args": ["--quiet"],
                "binary": {
                    "path": str(binary),
                    "sha256": census.measurement.sha256(binary),
                    "version": "fixture\n",
                },
            }
            (shard / "metadata.json").write_text(
                json.dumps(
                    {
                        "profiles": [profile],
                        "shards": 1,
                        "shard": 0,
                        "timeout_seconds": 30,
                        "manifest_sha256": census.measurement.sha256(manifest),
                    }
                )
            )
            (shard / "summary.json").write_text(json.dumps({"stopped": False}))
            (shard / "rows.jsonl").write_text(
                json.dumps(
                    {
                        "file": "case.smt2",
                        "profile": "candidate",
                        "input_sha256": digest,
                        "status": "ok",
                        "answers": ["sat"],
                        "exit": 0,
                        "timeout": False,
                        "wall_seconds": 0.1,
                    }
                )
                + "\n"
            )
            args = SimpleNamespace(
                campaign=campaign,
                manifest=manifest,
                root=inputs,
                shards=1,
                out=root / "replays",
            )
            with mock.patch.dict("os.environ", {"SLURM_JOB_ID": "unit-test"}):
                bridge.export(args)
            parent = json.loads((args.out / "shard-0/provenance.json").read_text())
            self.assertEqual(parent["inputs"], {"case.smt2": digest})
            self.assertEqual(parent["solver"]["version"], "fixture")
            self.assertEqual(
                json.loads((args.out / "export.json").read_text())["expected_sat"], 1
            )
            (shard / "rows.jsonl").write_text("")
            args.out = root / "incomplete"
            with self.assertRaises(AssertionError):
                bridge.export(args)

    def test_first_stop_record_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "STOP.json"
            census.record_stop(path, {"first": True})
            census.record_stop(path, {"second": True})
            self.assertEqual(json.loads(path.read_text()), {"first": True})


if __name__ == "__main__":
    unittest.main()

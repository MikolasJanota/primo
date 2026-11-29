"""Protect measurement admission, complete pairing and response framing."""

import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from benchmark_parser import (
    aggregate,
    answer_status,
    execute,
    response_items,
    run,
    validate_runs,
)


def result(text, code=0, timeout=False):
    return {"stdout": text, "stderr": "", "exit": code, "timeout": timeout}


def rows():
    return [
        {
            "file": "a.smt2",
            "input_sha256": "hash",
            "profile": "tree",
            "groups": ["all"],
            "mode": "typed",
            "transport": "stream",
            "trial": trial,
            "warmup": trial == -1,
            "status": "ok",
            "seconds": 10 if trial == -1 else trial + 1,
            "probe": {"units": 8, "checksum": 123, "skipped_queries": 1},
        }
        for trial in range(-1, 5)
    ]


def metadata():
    return [
        {
            "phase": "probes",
            "repeats": 5,
            "warmups": 1,
            "timeout_seconds": 120,
            "memory_bytes": 100000,
            "manifest_sha256": "manifest",
            "profiles_config_sha256": "config",
            "driver_sha256": "driver",
            "shards": 1,
            "shard": 0,
            "modes": ["typed"],
            "transports": ["stream"],
            "entries": [{"file": "a.smt2", "sha256": "hash", "groups": ["all"]}],
            "profiles": [{"id": "tree", "binary": {"sha256": "binary"}}],
        }
    ]


class ParserBenchmarkTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("SLURM_JOB_ID"), "execution checks require SLURM"
    )
    def test_profile_backend_is_forwarded_and_recorded_for_every_trial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "a.smt2"
            source.write_text("(assert true)")
            marker = root / "arguments.jsonl"
            fixture = root / "probe"
            fixture.write_text(
                "#!/usr/bin/env python3\nimport sys,json\nfrom pathlib import Path\n"
                "if '--version' in sys.argv:\n print('probe metrics: 0'); raise SystemExit(0)\n"
                f"with Path({str(marker)!r}).open('a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\n"
                "print(json.dumps({'status':'ok','metrics_enabled':0,'seconds':0.1,"
                "'units':1,'checksum':7,'skipped_queries':0}))\n"
            )
            fixture.chmod(0o755)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "entries": [
                            {
                                "file": source.name,
                                "sha256": hashlib.sha256(
                                    source.read_bytes()
                                ).hexdigest(),
                                "logic": "QF_UF",
                                "kind": "non-incremental",
                                "size": "small",
                                "structure": "plain",
                                "sources": [],
                            }
                        ]
                    }
                )
            )
            profiles = root / "profiles.json"
            profiles.write_text(
                json.dumps(
                    [{"id": "events", "probe": str(fixture), "parser": "events"}]
                )
            )
            output = root / "out"
            run(
                SimpleNamespace(
                    manifest=manifest,
                    root=root,
                    profiles=profiles,
                    phase="probes",
                    modes="typed",
                    transports="preload",
                    repeats=5,
                    timeout=3,
                    memory_bytes=256 * 1024 * 1024,
                    shards=1,
                    shard=0,
                    out=output,
                )
            )
            invocations = [json.loads(line) for line in marker.read_text().splitlines()]
            self.assertEqual(len(invocations), 6)
            self.assertTrue(
                all(
                    a == ["typed", "preload", "auto", "compat", str(source), "events"]
                    for a in invocations
                )
            )
            records = [
                json.loads(line)
                for line in (output / "rows.jsonl").read_text().splitlines()
            ]
            self.assertTrue(all(r["command"][-1] == "events" for r in records))
            identity = json.loads((output / "metadata.json").read_text())
            self.assertEqual(identity["profiles"][0]["parser"], "events")

    @unittest.skipUnless(
        os.environ.get("SLURM_JOB_ID"), "execution checks require SLURM"
    )
    def test_first_failed_execution_retains_all_rows_without_repeating_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "a.smt2"
            source.write_text("(check-sat)")
            marker = root / "executions"
            fixture = root / "fixture"
            fixture.write_text(
                "#!/usr/bin/env python3\nimport sys\nfrom pathlib import Path\n"
                "if '--version' in sys.argv:\n print('failure fixture'); raise SystemExit(0)\n"
                f"with Path({str(marker)!r}).open('a') as stream: stream.write('x')\n"
                "print('sat'); raise SystemExit(1)\n"
            )
            fixture.chmod(0o755)
            manifest = root / "manifest.json"
            entry = {
                "file": source.name,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "logic": "QF_UF",
                "kind": "non-incremental",
                "size": "small",
                "structure": "plain",
                "sources": ["failure-fixture"],
            }
            manifest.write_text(json.dumps({"entries": [entry]}))
            profiles = root / "profiles.json"
            profiles.write_text(
                json.dumps(
                    [{"id": "fixture", "solver": str(fixture), "solver_args": []}]
                )
            )
            out = root / "results"
            run(
                SimpleNamespace(
                    manifest=manifest,
                    profiles=profiles,
                    root=root,
                    out=out,
                    phase="solve",
                    repeats=5,
                    timeout=5,
                    memory_bytes=1024**3,
                    modes="typed",
                    transports="stream",
                    shards=1,
                    shard=0,
                )
            )
            observed = [
                json.loads(line)
                for line in (out / "rows.jsonl").read_text().splitlines()
            ]
            self.assertEqual(marker.read_text(), "x")
            self.assertEqual(len(observed), 6)
            self.assertEqual(observed[0]["status"], "error")
            for row in observed[1:]:
                self.assertEqual(row["status"], "not-run-after-failure")
                self.assertIsNone(row["seconds"])
                self.assertIsNone(row["exit"])
                self.assertEqual(row["failure_artifact"], observed[0]["artifact"])
            validate_runs([json.loads((out / "metadata.json").read_text())], observed)
            self.assertEqual(
                next(iter(aggregate(observed).values()))["status"],
                "incomplete-or-failed",
            )

    @unittest.skipUnless(
        os.environ.get("SLURM_JOB_ID"), "execution checks require SLURM"
    )
    def test_exec_wrapper_keeps_post_answer_exit_and_child_rss(self):
        observed = execute(
            [sys.executable, "-c", "print('sat'); raise SystemExit(1)"],
            5,
            1024**3,
            min(os.sched_getaffinity(0)),
        )
        self.assertEqual(observed["exit"], 1)
        self.assertEqual(answer_status(observed)[0], "error")
        self.assertGreater(observed["rss_kib"], 0)
        self.assertGreaterEqual(
            observed["launcher_wall_seconds"], observed["wall_seconds"]
        )

    def test_answer_text_inside_models_and_strings_is_not_an_answer(self):
        model = "sat\n(model (define-fun |a\nunsat\n| () Bool true) (define-fun |(error fake)| () Bool false))"
        self.assertEqual(answer_status(result(model)), ("ok", ["sat"]))
        self.assertEqual(
            answer_status(result("(model (define-fun |sat| () Bool true))")),
            ("no-answer", []),
        )
        self.assertEqual(
            response_items('(error "a""(error fake)") sat'),
            ['(error "a""(error fake)")', "sat"],
        )

    def test_status_overrides_answers_including_post_answer_failure(self):
        for code in (1, 2, 125):
            self.assertEqual(answer_status(result("sat\n", code))[0], "error")
        self.assertEqual(answer_status(result("sat\n", -11)), ("crash", []))
        self.assertEqual(answer_status(result("sat\n", timeout=True)), ("timeout", []))
        self.assertEqual(answer_status(result('sat\n(error "x")'))[0], "error")
        self.assertEqual(answer_status(result("sat\nunsupported"))[0], "unsupported")
        self.assertEqual(answer_status(result("sat\nunknown"))[0], "unknown")
        self.assertEqual(answer_status(result("sat\ngarbage"))[0], "error")
        self.assertEqual(answer_status(result("sat\n(model"))[0], "error")

    def test_legacy_string_and_multiline_quoted_name_framing(self):
        text = '(error "escaped\\"quote")\nunsat'
        self.assertEqual(response_items(text, legacy=True)[-1], "unsat")
        self.assertEqual(answer_status(result(text)), ("error", ["unsat"]))
        self.assertEqual(
            response_items(";sat\r\n(model (|a)\n;unsat| true))\nsat"),
            ["(model (|a)\n;unsat| true))", "sat"],
        )

    def test_median_and_mad_exclude_warmup(self):
        v = next(iter(aggregate(rows()).values()))
        self.assertEqual(v["status"], "ok")
        self.assertEqual(v["median"], 3)
        self.assertEqual(v["mad"], 1)
        self.assertEqual((v["min"], v["max"]), (1, 5))

    def test_failed_missing_duplicate_unstable_and_infinite_trials_exclude_pair(self):
        original = rows()
        variations = [original[:-1], original + [copy.deepcopy(original[-1])]]
        for field, value in (("status", "crash"), ("seconds", float("inf"))):
            changed = copy.deepcopy(original)
            changed[-1][field] = value
            variations.append(changed)
        changed = copy.deepcopy(original)
        changed[0]["status"] = "error"
        variations.append(changed)
        changed = copy.deepcopy(original)
        changed[-1]["probe"]["checksum"] += 1
        variations.append(changed)
        for changed in variations:
            self.assertEqual(
                next(iter(aggregate(changed).values()))["status"],
                "incomplete-or-failed",
            )

    def test_run_integrity_requires_all_shards_and_exact_rows(self):
        validate_runs(metadata(), rows())
        for changed in (rows()[:-1], rows() + [rows()[0]]):
            with self.assertRaises(ValueError):
                validate_runs(metadata(), changed)
        changed = rows()
        changed[0]["input_sha256"] = "other"
        with self.assertRaises(ValueError):
            validate_runs(metadata(), changed)
        m = metadata()
        m[0]["shards"] = 2
        with self.assertRaises(ValueError):
            validate_runs(m, rows())

    def test_mixed_configuration_and_diagnostic_times_are_rejected(self):
        for key, value in (
            ("driver_sha256", "other"),
            ("phase", "solve"),
            ("timeout_seconds", 30),
        ):
            m = metadata() * 2
            m[1] = copy.deepcopy(m[1])
            m[1][key] = value
            with self.assertRaises(ValueError):
                validate_runs(m, rows())
        m = metadata()
        m[0]["phase"] = "counters"
        with self.assertRaises(ValueError):
            validate_runs(m, rows())


if __name__ == "__main__":
    unittest.main()

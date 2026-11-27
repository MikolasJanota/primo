"""Reject stale build provenance and silently skipped uM test suites."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from qualify_um_tests import check_log, prepare
from replay_checker_update import (
    ARITHMETIC_BINARIES,
    FUZZ_BINARIES,
    SAT_BINARIES,
    build_hashes,
)


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.checker = self.root / "checker"
        self.report = self.root / "receipt"
        self.checker.mkdir()
        self.report.mkdir()
        self.names = ARITHMETIC_BINARIES | SAT_BINARIES
        self.lines = []
        for name in sorted(self.names):
            p = self.checker / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(name.encode())
            self.lines.append(hashlib.sha256(p.read_bytes()).hexdigest() + "  " + name)
        (self.report / "FINISHED").write_text("unit\n")
        (self.report / "revision.txt").write_text("new-revision\n")
        self.write_inventory(self.lines)
        self.git = patch(
            "replay_checker_update.subprocess.check_output",
            side_effect=lambda command, **_kw: (
                "new-revision\n" if "rev-parse" in command else ""
            ),
        )
        self.git.start()
        self.addCleanup(self.git.stop)

    def write_inventory(self, lines):
        (self.report / "binaries.sha256").write_text("\n".join(lines) + "\n")

    def test_current_build_qualifies_all_fuzz_executables(self):
        hashes = build_hashes(self.checker, self.report, "new-revision", required=FUZZ_BINARIES)
        self.assertEqual(set(hashes), self.names)

    def test_old_receipt_cannot_qualify_current_sources(self):
        (self.report / "revision.txt").write_text("old-revision\n")
        with self.assertRaisesRegex(ValueError, "receipt revision"):
            build_hashes(self.checker, self.report, "new-revision")

    def test_legacy_arithmetic_inventory_cannot_qualify_fuzzer(self):
        self.write_inventory([x for x in self.lines if x.split()[-1] in ARITHMETIC_BINARIES])
        self.assertEqual(len(build_hashes(self.checker, self.report, "new-revision")), 6)
        with self.assertRaisesRegex(ValueError, "required checker binaries"):
            build_hashes(self.checker, self.report, "new-revision", required=FUZZ_BINARIES)

    def test_changed_sat_executable_is_rejected(self):
        (self.checker / "sat/prove-lrat").write_text("stale or replaced executable")
        with self.assertRaisesRegex(ValueError, "binary differs"):
            build_hashes(self.checker, self.report, "new-revision", required=FUZZ_BINARIES)

    def test_duplicate_inventory_entry_is_rejected(self):
        self.write_inventory(self.lines + self.lines[:1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            build_hashes(self.checker, self.report, "new-revision")

    def test_unexpected_inventory_is_rejected(self):
        self.write_inventory(self.lines[:-1])
        with self.assertRaisesRegex(ValueError, "inventory"):
            build_hashes(self.checker, self.report, "new-revision")

    def test_solver_discovery_is_provisioned_and_wrong_target_is_rejected(self):
        solver = self.root / "cadical"
        solver.write_bytes(b"qualified SAT dependency")
        checksum = hashlib.sha256(solver.read_bytes()).hexdigest()
        with patch("qualify_um_tests.CADICAL_SHA256", checksum):
            result = prepare(self.checker, self.report, "new-revision", solver)
            self.assertEqual(Path(result["test_solver"]).resolve(), solver)
            Path(result["test_solver"]).unlink()
            Path(result["test_solver"]).write_bytes(b"unqualified replacement")
            with self.assertRaisesRegex(ValueError, "discovery"):
                prepare(self.checker, self.report, "new-revision", solver)

    def test_skips_and_missing_success_markers_are_rejected(self):
        log = self.root / "tests.out"
        success = "LRA: source challenges, replay passed\nLIA: universal cut laws, replay passed\n"
        log.write_text(success)
        check_log(log)
        for text in (success + "LRA end-to-end tests skipped\n", "", success.splitlines()[0]):
            with self.subTest(text=text):
                log.write_text(text)
                with self.assertRaises(ValueError):
                    check_log(log)


if __name__ == "__main__":
    unittest.main()

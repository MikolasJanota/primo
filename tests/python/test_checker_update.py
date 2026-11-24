"""Acceptance and interrupted-transport regressions for paired checker replays."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from replay_checker_handoff import pipeline_status
from replay_checker_update import kernel_markers, send_certificate


class CheckerUpdateTests(unittest.TestCase):
    def test_early_inconsistency_marker_cannot_be_hidden_by_long_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.out"
            path.write_text(
                "Inconsistency proven!\n" + "padding\n" * 10000 + "challenge proven\n"
            )
            self.assertEqual(
                pipeline_status({"state": "ok"}, [0, 0], kernel_markers(path)),
                "proof_error",
            )
            path.write_text("challenge proven\n")
            self.assertEqual(
                pipeline_status({"state": "error"}, [1, 0], kernel_markers(path)),
                "proof_error",
            )

    def test_interrupt_kills_readers_before_buffered_writer_close(self):
        events = []

        def interrupted_write(_data):
            raise InterruptedError("cancel transport")

        writer = SimpleNamespace(
            write=interrupted_write, close=lambda: events.append("close")
        )
        producer = SimpleNamespace(stdin=writer)
        kernel = SimpleNamespace()
        with tempfile.TemporaryDirectory() as directory:
            native = Path(directory) / "native.sexp"
            native.write_text("(primo-conflicts\n  (version 3)\n  (logic QF_LIA)\n)")
            with (
                mock.patch(
                    "replay_checker_update.stop_group",
                    side_effect=lambda child: events.append(
                        "producer" if child is producer else "kernel"
                    ),
                ),
                self.assertRaises(InterruptedError),
            ):
                send_certificate(producer, kernel, native, "QF_LIA", {})
        self.assertEqual(events, ["producer", "kernel", "close"])


if __name__ == "__main__":
    unittest.main()

"""Inventory coverage and fallback selection for the full checker replay."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from prepare_checker_full_sweep import prepare


def row(index, complete=True):
    result = {
        "logic": "QF_LIA",
        "file": f"family/{index}.smt2",
        "input_sha256": str(index),
        "status": "verified",
        "shard": 0,
        "index": index,
    }
    if complete:
        for kind in ("native", "statement"):
            result[kind + "_sha256"] = "fingerprint"
            result[kind + "_bytes"] = 10
    return result


class FullSweepTests(unittest.TestCase):
    def test_every_identity_runs_once_and_missing_inputs_survive_filter(self):
        source = [row(i, i % 2 == 0) for i in range(11)]
        selection, fallback, plan = prepare({"rows": source}, 3)
        self.assertEqual(selection["counts"], {"proof": 6, "stream": 5})
        self.assertEqual(
            sorted(i for worker in plan["workers"] for i in worker), list(range(11))
        )
        self.assertEqual(len(fallback["rows"]), 5)
        self.assertTrue(all(r["status"] != "verified" for r in fallback["rows"]))
        self.assertEqual([r["status"] for r in source], ["verified"] * 11)
        self.assertEqual(
            [c["fallback_index"] for c in selection["cases"] if c["mode"] == "stream"],
            list(range(5)),
        )

    def test_duplicate_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            prepare({"rows": [row(0), row(0)]}, 2)


if __name__ == "__main__":
    unittest.main()

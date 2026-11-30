"""Inventory coverage and fallback selection for the full checker replay."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from prepare_checker_full_sweep import prepare, prepare_upstream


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


class UpstreamSweepTests(unittest.TestCase):
    def setUp(self):
        self.inventory = {"rows": [row(i, i == 0) for i in range(6)]}
        self.audit = {"cases": [{"case": c, "finished": True, "seconds": i + 1,
                                 "status": {4: "native_error", 5: "native_incomplete"}.get(
                                     i, "verified")}
                                for i, c in enumerate(self.inventory["rows"])]}
        self.saved = {"cases": prepare({"rows": [row(1)]}, 1)[0]["cases"]}
        self.workspace = {"cases": prepare({"rows": [row(2)]}, 1)[0]["cases"]}

    def prepare(self):
        return prepare_upstream(self.inventory, self.audit, self.saved, self.workspace, 2)

    def test_partition_roots_exclusions_and_fallback_reindexing(self):
        before = copy.deepcopy((self.inventory, self.audit, self.saved, self.workspace))
        selection, fallback, plan, excluded = self.prepare()
        self.assertEqual(selection["counts"], {"proof": 3, "stream": 1})
        self.assertEqual(selection["artifact_sets"], {"saved": 2, "workspace-results": 1})
        self.assertEqual([c["full_sweep_index"] for c in selection["cases"]], [0, 1, 2, 3])
        self.assertEqual([c["full_sweep_index"] for c in excluded["cases"]], [4, 5])
        self.assertEqual(selection["cases"][-1]["fallback_index"], 0)
        self.assertEqual(fallback["rows"][0]["file"], "family/3.smt2")
        self.assertEqual(fallback["rows"][0]["status"], "needs_reexport")
        self.assertEqual(sorted(i for worker in plan["workers"] for i in worker), [0, 1, 2, 3])
        self.assertEqual((self.inventory, self.audit, self.saved, self.workspace), before)

    def test_missing_audit_identity_rejected(self):
        self.audit["cases"].pop()
        with self.assertRaisesRegex(ValueError, "identities differ"):
            self.prepare()

    def test_duplicate_audit_identity_rejected(self):
        self.audit["cases"].append(self.audit["cases"][0])
        with self.assertRaisesRegex(ValueError, "distinct terminal"):
            self.prepare()

    def test_nonterminal_audit_rejected(self):
        self.audit["cases"][0]["finished"] = False
        with self.assertRaisesRegex(ValueError, "distinct terminal"):
            self.prepare()

    def test_changed_input_identity_rejected(self):
        self.audit["cases"][0] = copy.deepcopy(self.audit["cases"][0])
        self.audit["cases"][0]["case"]["input_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "identities differ"):
            self.prepare()

    def test_duplicate_replacement_rejected(self):
        self.workspace = copy.deepcopy(self.saved)
        with self.assertRaisesRegex(ValueError, "one original"):
            self.prepare()

    def test_excluded_replacement_rejected(self):
        self.saved = {"cases": prepare({"rows": [row(4)]}, 1)[0]["cases"]}
        with self.assertRaisesRegex(ValueError, "excluded native"):
            self.prepare()

    def test_unpinned_workspace_statement_rejected(self):
        self.workspace["cases"][0]["statement"].pop("sha256")
        with self.assertRaisesRegex(ValueError, "both pinned"):
            self.prepare()

    def test_loading_probe_rejected(self):
        self.workspace["cases"][0]["mode"] = "producer_load_probe"
        with self.assertRaisesRegex(ValueError, "complete proof"):
            self.prepare()


if __name__ == "__main__":
    unittest.main()

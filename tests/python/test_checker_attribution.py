"""Pure attribution conservation and immutable-input mapping checks."""

import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from arithmetic_certificate_index import index_certificate
from check_lra_certificate import parse
from checker_attribution import FIELDS, join_costs, kernel_points, scopes, summarize
from prepare_micromath_attribution import bracket_end, patch_cut_loops


class AttributionTests(unittest.TestCase):
    def test_fixture_indices_have_exact_byte_spans_and_cut_labels(self):
        root = Path(__file__).resolve().parents[1] / "fixtures/checker-attribution"
        for logic in ("lra", "lia"):
            source = root / logic / "native.sexp"
            rows = list(index_certificate(source))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["premises"], 2)
            data = source.read_bytes()
            row = rows[0]
            fragment = data[row["start"] : row["end"]]
            self.assertEqual(parse(fragment.decode()), parse(data.decode())[-1][1])
            self.assertEqual(hashlib.sha256(fragment).hexdigest(), row["sha256"])
            if logic == "lia":
                self.assertEqual([r["label"] for r in row["cuts"]], ["c0", "c1"])
                self.assertEqual(row["cuts"][0]["divisor_bits"], 2)
                for cut in row["cuts"]:
                    self.assertTrue(
                        data[cut["start"] : cut["end"]].startswith(b"(cut ")
                    )

    def synthetic(self):
        root = dict(
            zip(FIELDS, (1, 0, 0, 0, "conflict-lia", 2, 12, 100, 150, 4, 40, 0))
        )
        child = dict(zip(FIELDS, (2, 1, 0, 0, "cut", 4, 10, 60, 90, 6, 60, 0)))
        return [child, root]

    def write_scopes(self, path, rows):
        path.write_text(
            "".join(",".join(str(row[key]) for key in FIELDS) + "\n" for row in rows)
        )

    def test_nested_accounting_partitions_and_retains_unattributed_work(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scopes.csv"
            self.write_scopes(path, self.synthetic())
            rows, children = scopes(path)
            points = {
                0: (0, 0),
                2: (20, 40),
                4: (40, 80),
                10: (100, 200),
                12: (120, 240),
                15: (150, 300),
            }
            inputs = [
                {
                    "index": 0,
                    "start": 10,
                    "end": 200,
                    "sha256": "input",
                    "premises": 2,
                    "shape": {},
                    "cuts": [{"index": 0}],
                }
            ]
            rows = join_costs(rows, children, points, inputs)
            result = summarize(rows, 15, points, inputs)
            self.assertEqual(result["covered_steps"], 10)
            self.assertEqual(result["unattributed_steps"], 5)
            self.assertEqual(
                sum(p["kernel_cpu_ns"] for p in result["exclusive_phases"].values()),
                100,
            )
            self.assertEqual(result["exclusive_phases"]["conflict-lia"]["steps"], 4)

    def test_bad_parent_containment_or_exclusive_totals_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scopes.csv"
            for field, value in (
                ("parent", 99),
                ("end", 13),
                ("exclusive_steps", 5),
                ("producer_exclusive_cpu_ns", 59),
            ):
                rows = copy.deepcopy(self.synthetic())
                rows[0][field] = value
                self.write_scopes(path, rows)
                with self.assertRaises(ValueError):
                    scopes(path)

    def test_kernel_points_require_exact_coverage_and_monotone_clocks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "points.csv"
            for text in (
                "0,1,2\n2,3,4\n",
                "0,1,2\n1,0,3\n2,4,5\n",
                "0,1,2\n1,2,3\n1,3,4\n2,4,5\n",
            ):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    kernel_points(path, {0, 1, 2})

    def test_patch_boundaries_ignore_braces_in_comments_and_strings(self):
        source = '{ /* } */ const char *s="}"; { } } trailing'
        self.assertEqual(source[bracket_end(source, 0) :], "} trailing")
        # An unrelated source is rejected, rather than silently instrumented.
        with self.assertRaises(ValueError):
            patch_cut_loops("int unrelated(void) { return 0; }")


if __name__ == "__main__":
    unittest.main()

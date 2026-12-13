import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import check


class ArchiveTests(unittest.TestCase):
    def test_replay(self):
        results = check.report()
        self.assertEqual(len(results["trial"]), 118)
        flags = {r["source"]: [f["factor"] for f in r["flags"]]
                 for r in results["trial"] if r["flags"]}
        self.assertEqual(flags, {
            "2212381707654859776": [3], "1964345559610717056": [3],
            "5713364238170866816": [2], "276097200922513536": [2],
        })
        self.assertEqual(len(results["refit"]), 5)
        self.assertTrue(flags.keys() <= {r["source"] for r in results["refit"]})
        self.assertFalse(any(r["flags"] or r["skipped"] for r in results["refit"]))
        json.dumps(results, allow_nan=False)

    def test_missing_measurements(self):
        rows = check.report()["trial"]
        self.assertEqual(Counter(r["status"] for r in rows),
                         {"flagged": 4, "partial": 33, "inconclusive": 8, "unflagged": 73})
        self.assertEqual(Counter(reason for r in rows for reason in r["skip_reasons"].values()),
                         {"missing depth": 4, "missing timing error": 2, "too few cycles": 32,
                          "insufficient instrument or cycle coverage": 31})
        sparse = check.report("4312382048365324544")["trial"][0]
        self.assertEqual(sparse["status"], "inconclusive")
        self.assertEqual(len(sparse["skipped"]), 3)
        self.assertIsNone(check.empty_class([[0, 0.01], [1, 0.01]], [[0, 2], [2, 2]]))
        self.assertIsNone(check.empty_class([[float("nan"), 0], [1, 0.1]], [[0, 4], [4, 4]]))

    def test_invalid_csv(self):
        header, first = (check.DATA / "trial.csv").read_text().splitlines()[:2]
        with tempfile.TemporaryDirectory() as tmp, patch.object(check, "DATA", Path(tmp)):
            path = check.DATA / "trial.csv"
            for columns, row in [
                ("Per," + header, "999," + first),
                (header.replace("Dur_h", "other"), first),
                (header, first + ",extra"), (header, "123,1"),
                (header, first.replace("2.6970423", "nan")),
            ]:
                with self.subTest(columns=columns, row=row), self.assertRaises(ValueError):
                    path.write_text(columns + "\n" + row + "\n", encoding="utf-8")
                    check.read_rows("trial.csv")

    def test_invalid_summary(self):
        first = next(iter(check.read_rows("trial.csv").values()))
        for field, value in [("oe_cycles", "[[1,0],[0,1]]"), ("m3_cycles", "[]"),
                             ("oe_reldepth", "[[],[]]"), ("oe_dt_inst", '{"a":[1]}')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                check.assess({**first, field: value})

    def test_missing_cycles(self):
        depths = [[1, 0.1], [0.1, 0.05]]
        for count, expected in [([0, 0], False), ([0, 2], False), ([0, 3], True),
                                ([1, 5], True), ([2, 5], False)]:
            with self.subTest(count=count):
                self.assertEqual(check.empty_class(depths, [[5, 5], count]), expected)

    def test_thresholds(self):
        counts = [[0, 4], [4, 4]]
        for depths in ([[0.25, 0.01], [1, 0.1]], [[0.1, 0.1], [1, 0.1]],
                       [[0.1, 0.01], [0.5, 0.01]], [[0.1, 0.01], [1, 0.2]]):
            self.assertFalse(check.empty_class(depths, counts))

    def test_timing_consistency(self):
        row = dict(oe_dt_err_min="3", oe_dt_min="15", Dur_h="5",
                   oe_dt_inst='{"a":[15,3,5]}', oe_cycles="[[3,3],[3,3]]")
        self.assertTrue(check.alternating_times(row))
        self.assertFalse(check.alternating_times(dict(row, Dur_h="6")))
        self.assertFalse(check.alternating_times(dict(row, oe_dt_err_min="3.1")))
        sparse = dict(row, oe_cycles="[[2,3],[3,3]]", oe_dt_min="0")
        self.assertIsNone(check.alternating_times(sparse))
        self.assertIsNone(check.alternating_times(dict(row, oe_dt_inst="{}")))
        self.assertIs(check.alternating_times(dict(sparse, oe_dt_inst='{"a":[0,3,0],"b":[0,3,0]}')),
                      False)
        row.update(oe_dt_inst='{"a":[15,3,5],"b":[-6,3,-2]}')
        self.assertFalse(check.alternating_times(row))
        row.update(oe_dt_inst='{"a":[12,4,3],"b":[6,3,2]}')
        self.assertTrue(check.alternating_times(row))


if __name__ == "__main__":
    unittest.main()

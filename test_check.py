import json
import unittest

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
        self.assertEqual(sum("3-group depth" in r["skipped"] for r in rows), 4)
        self.assertEqual(sum("odd-even timing" in r["skipped"] for r in rows), 2)
        self.assertIsNone(check.empty_class([[float("nan"), 0], [1, 0.1]], [[0, 4], [4, 4]]))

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
        self.assertFalse(check.alternating_times(dict(row, oe_cycles="[[2,3],[3,3]]")))
        row.update(oe_dt_inst='{"a":[15,3,5],"b":[-6,3,-2]}')
        self.assertFalse(check.alternating_times(row))
        row.update(oe_dt_inst='{"a":[12,4,3],"b":[6,3,2]}')
        self.assertTrue(check.alternating_times(row))


if __name__ == "__main__":
    unittest.main()

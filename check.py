"""Recalculate period warnings from archived eclipse fits using Python 3.

Adapted from I. H. Barbhuiya, doi:10.5281/zenodo.25056783, CC BY 4.0.
This standalone implementation uses only the fitted summary columns.
"""

import argparse
import csv
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def read_rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as source:
        rows = {}
        for row in csv.DictReader(source):
            key = row["Gaia_DR4"]
            if key in rows:
                raise ValueError(f"Duplicate source {key} in {name}")
            rows[key] = row
        return rows


def empty_class(depths, counts):
    """Is one group flat while the other groups show strong eclipses?"""
    if any(pair is None or any(v is None or not math.isfinite(v) for v in pair)
           for pair in depths):
        return None
    for i, ((depth, error), (hits, covered)) in enumerate(zip(depths, counts)):
        if depth >= 0.25 or error >= 0.10 or covered < 3 or hits > 0.2 * covered:
            continue
        if all(d > 0.5 and d > 5 * s for j, (d, s) in enumerate(depths) if j != i):
            return True
    return False


def alternating_times(row):
    """Do even and odd cycles have a consistent, significant timing offset?"""
    if not row["oe_dt_err_min"]:
        return None
    dt = float(row["oe_dt_min"])
    error = float(row["oe_dt_err_min"])
    duration = 60 * float(row["Dur_h"])
    if not all(map(math.isfinite, (dt, error, duration))) or error <= 0:
        return None
    if abs(dt) < max(5 * error, 0.05 * duration):
        return False
    instruments = json.loads(row["oe_dt_inst"])
    strong = [v for v in instruments.values() if abs(v[2]) >= 2]
    if any(v[0] * dt <= 0 for v in strong):
        return False
    counts = json.loads(row["oe_cycles"])
    return len(strong) >= 2 or (
        any(abs(v[2]) >= 5 for v in strong) and min(n for n, _ in counts) >= 3
    )


def assess(row):
    """Evaluate each rule independently. An unavailable test is never a pass."""
    flags = []
    skipped = []
    for factor, key in ((3, "m3"), (2, "oe")):
        counts = json.loads(row[key + "_cycles"])
        empty = empty_class(json.loads(row[key + "_reldepth"]), counts)
        if empty is None:
            skipped.append(f"{factor}-group depth")
        elif empty:
            ratios = ", ".join(f"{hits}/{total}" for hits, total in counts)
            flags.append({"factor": factor, "reason": f"eclipses by group: {ratios}"})
    timing = alternating_times(row)
    if timing is None:
        skipped.append("odd-even timing")
    elif timing:
        flags.append({"factor": 2, "reason": f"odd-even offset: {row['oe_dt_min']} min"})
    return {"source": row["Gaia_DR4"], "period_days": float(row["Per"]),
            "flags": flags, "skipped": skipped}


def report(source=None):
    out = {}
    for name in ("trial", "refit"):
        rows = read_rows(name + ".csv")
        out[name] = [assess(row) for key, row in rows.items() if source in (None, key)]
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="show one Gaia DR4 source ID")
    parser.add_argument("--json", action="store_true", help="include every result as JSON")
    args = parser.parse_args()
    results = report(args.source)
    if not results["trial"]:
        parser.error("source ID absent from the trial table")
    if args.json:
        print(json.dumps(results, indent=2, allow_nan=False))
        return
    for name, rows in results.items():
        if not rows:
            print("No refit for this source in the archive.")
            continue
        count = sum(bool(row["flags"]) for row in rows)
        print(f"{name.capitalize()}: {count} of {len(rows)} periods flagged")
        for row in rows:
            if args.source or row["flags"] or name == "refit":
                print(f"  {row['source']}   {row['period_days']} days")
                for flag in row["flags"]:
                    print(f"    Check {flag['factor']}P ({flag['reason']})")
        for test in sorted({s for row in rows for s in row["skipped"]}):
            ids = [row["source"] for row in rows if test in row["skipped"]]
            print(f"  Skipped {test} for {len(ids)}: {', '.join(ids)}")


if __name__ == "__main__":
    main()

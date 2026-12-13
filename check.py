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
FIELDS = ("Gaia_DR4", "Per", "Dur_h", "oe_dt_min", "oe_dt_err_min",
          "oe_reldepth", "oe_dt_inst", "oe_cycles", "m3_reldepth", "m3_cycles")


def read_rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as source:
        rows = {}
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if len(set(header)) != len(header):
            raise ValueError(f"{name}: duplicate header")
        if set(header) != set(FIELDS):
            raise ValueError(f"{name}: expected columns {', '.join(FIELDS)}")
        for cells in reader:
            if len(cells) != len(header):
                raise ValueError(f"{name} line {reader.line_num}: expected {len(header)} fields")
            row = dict(zip(header, cells))
            key = row["Gaia_DR4"]
            if not key.isdigit():
                raise ValueError(f"{name} line {reader.line_num}: invalid source ID")
            if key in rows:
                raise ValueError(f"Duplicate source {key} in {name}")
            if not (0 < float(row["Per"]) < math.inf and 0 < float(row["Dur_h"]) < math.inf):
                raise ValueError(f"{name} line {reader.line_num}: invalid period or duration")
            rows[key] = row
        if not rows:
            raise ValueError(f"{name}: no measurements")
        return rows


def missing_depth(depths):
    return any(pair is None or any(v is None or not math.isfinite(v) for v in pair)
               for pair in depths)


def empty_class(depths, counts):
    """Is one group flat while the other groups show strong eclipses?"""
    if missing_depth(depths):
        return None
    if not any(covered >= 3 for _, covered in counts):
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
        raise ValueError("invalid timing measurement")
    instruments = json.loads(row["oe_dt_inst"])
    if not isinstance(instruments, dict) or any(
            not isinstance(v, list) or len(v) != 3 or
            not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)
            for v in instruments.values()):
        raise ValueError("invalid instrument timing data")
    counts = json.loads(row["oe_cycles"])
    repeated = min(n for n, _ in counts) >= 3
    # Check eligibility before looking at the measured timing shift.
    if not instruments or (len(instruments) == 1 and not repeated):
        return None
    if abs(dt) < max(5 * error, 0.05 * duration):
        return False
    strong = [v for v in instruments.values() if abs(v[2]) >= 2]
    if any(v[0] * dt <= 0 for v in strong):
        return False
    return len(strong) >= 2 or (repeated and any(abs(v[2]) >= 5 for v in strong))


def assess(row):
    """Evaluate each rule independently. An unavailable test is never a pass."""
    flags = []
    reasons = {}
    for factor, key in ((3, "m3"), (2, "oe")):
        counts = json.loads(row[key + "_cycles"])
        depths = json.loads(row[key + "_reldepth"])
        if not all(isinstance(groups, list) and len(groups) == factor
                   for groups in (counts, depths)):
            raise ValueError(f"expected {factor} cycle and depth groups")
        if any(not isinstance(pair, list) or len(pair) != 2 or
               not all(type(n) is int for n in pair) or not 0 <= pair[0] <= pair[1]
               for pair in counts):
            raise ValueError(f"invalid {key} cycle counts")
        if any(not isinstance(pair, list) or len(pair) != 2 or
               not all(v is None or isinstance(v, (float, int)) for v in pair)
               for pair in depths if pair is not None):
            raise ValueError(f"invalid {key} depth measurements")
        empty = empty_class(depths, counts)
        if empty is None:
            reasons[f"{factor}-group depth"] = ("missing depth" if missing_depth(depths)
                                                  else "too few cycles")
        elif empty:
            ratios = ", ".join(f"{hits}/{total}" for hits, total in counts)
            flags.append({"factor": factor, "reason": f"eclipses by group: {ratios}"})
    timing = alternating_times(row)
    if timing is None:
        reasons["odd-even timing"] = ("missing timing error" if not row["oe_dt_err_min"]
                                      else "insufficient instrument or cycle coverage")
    elif timing:
        flags.append({"factor": 2, "reason": f"odd-even offset: {row['oe_dt_min']} min"})
    status = "flagged" if flags else "unflagged"
    if not flags and reasons:
        status = "inconclusive" if len(reasons) == 3 else "partial"
    return {"source": row["Gaia_DR4"], "period_days": float(row["Per"]),
            "flags": flags, "status": status, "skipped": list(reasons), "skip_reasons": reasons}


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
    try:
        results = report(args.source)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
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
        partial = sum(row["status"] == "partial" for row in rows)
        inconclusive = sum(row["status"] == "inconclusive" for row in rows)
        print(f"{name.capitalize()}: {count} of {len(rows)} periods flagged, "
              f"{partial} partial, {inconclusive} inconclusive")
        for row in rows:
            if args.source or row["status"] in ("flagged", "inconclusive") or name == "refit":
                print(f"  {row['source']}   {row['period_days']} days   {row['status']}")
                for flag in row["flags"]:
                    print(f"    Check {flag['factor']}P ({flag['reason']})")
                if args.source:
                    for test, reason in row["skip_reasons"].items():
                        print(f"    Skipped {test} ({reason})")


if __name__ == "__main__":
    main()

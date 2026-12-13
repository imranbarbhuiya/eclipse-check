"""Compare bundled measurements and inferred factors with the v1.1 Zenodo ZIP."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

from check import assess, read_rows

SHA256 = "b65ed5d84900fbc4e2210924cdfa791a2597b21e104db7b80da28bbc9916fa8e"


def verify(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the original unmodified v1.1 archive")
    with ZipFile(path) as archive:
        for name, suffix in (("trial", ""), ("refit", "_refits")):
            bundled = read_rows(name + ".csv")
            data = archive.read(f"validation/ephemeris/harmonic_v4e{suffix}.csv")
            originals = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
            if list(bundled) != [r["Gaia_DR4"] for r in originals]:
                raise ValueError(f"Source IDs or order differ in {name}")
            for original in originals:
                key = original["Gaia_DR4"]
                row = bundled[key]
                if row != {field: original[field] for field in row}:
                    raise ValueError(f"Measurement mismatch for {key} in {name}")
                flags = original["harmonic_flags"].split("; ")
                expected = [int(f.split("P")[0]) for f in flags if f]
                actual = [f["factor"] for f in assess(row)["flags"]]
                if expected != actual:
                    raise ValueError(f"Flag mismatch for {key} in {name}")
            print(f"{name}: {len(bundled)} rows match the archive, including flag factors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    try:
        verify(parser.parse_args().archive)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

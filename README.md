# Eclipse check

**Why did every third predicted eclipse go missing?** An initial fit for Gaia DR4
2212381707654859776 predicted an eclipse every 2.257 days. Number the predictions
in groups of three and count only the cycles with decisive observations.

| Position in each group | Eclipses detected | Cycles with usable coverage |
| --- | ---: | ---: |
| First | 48 | 49 |
| Second | 45 | 50 |
| Third | 0 | 41 |

Two stars can eclipse each other twice per orbit. If the eclipses fall about
one third of an orbit apart, a short trial period can line up with both and
predict a third eclipse that never happens. This pattern motivates a new fit
near three times the trial period. The archived refit gives **6.7718986 days**.

## Try it

Run from this directory with Python 3.9 or later. Everything runs offline
with the standard library.

```sh
python3 check.py --source 2212381707654859776
python3 check.py
python3 check.py --json
python3 -m unittest -v
```

The code recalculates warnings from fitted summaries. It reads the refitted
periods from a separate table. Reproducing those fits from the original light
curves requires the full pipeline and survey observations.

| Trial period in days | Reason to check the period | Archived refit in days |
| ---: | --- | ---: |
| 2.2572827 | Every third group member missing | 6.7718986 |
| 3.1407678 | One of three cycle groups empty | 9.422312 |
| 4.1731096 | Odd eclipses 167.7 minutes earlier | 8.3460298 |
| 4.7992195 | Odd eclipses 87.3 minutes later | 9.5981766 |

Four of 118 trials trigger warnings. Of the remaining trials, 73 have enough
data for all three rules, 33 for only some rules (`partial`) and eight for
none (`inconclusive`). All five archived refits have enough data for every
rule and none trigger a warning. The fifth system was refitted separately.

A depth rule needs usable depths in every group and at least three covered
cycles in at least one group. Timing needs an error estimate and either
two instruments or one with enough observed eclipses across both parities.
A warning takes precedence over a skipped rule. Use `--source` for individual
skip reasons or `--json` for all results.

## Decision rules

- **Missing eclipses.** Split cycles by the remainder after division by two
  or three. One group must have relative depth below 0.25, error below 0.10,
  at least three covered cycles and eclipses in at most 20% of them. Each
  other group must have depth above 0.5 and above five times its error.
  A gap in observations cannot count as a flat cycle.
- **Alternating times.** The odd-minus-even shift must reach five standard
  errors and 5% of the eclipse duration. Every instrument reaching two
  standard errors must agree in sign with the shift. Require at least two
  such instruments, or one reaching five standard errors with three or more
  eclipses of each parity across the combined observations.

These systems were used to develop the rules. This replay cannot establish
accuracy on other stars. Uneven sampling, changing depths and identical
eclipses can leave the period ambiguous even when no warning appears.

## Check against the archive

Download `gaia-var-oejv-deposit.zip` from [Zenodo v1.1](https://doi.org/10.5281/zenodo.25056783)
and run the optional verification from this directory.

```sh
python3 verify_archive.py /path/to/gaia-var-oejv-deposit.zip
```

This checks the archive SHA-256, compares every retained field in both CSVs
and compares the recomputed warning factors with the original verdicts.
The original verdicts are absent from the bundled inputs.

## Data and attribution

I. H. Barbhuiya (2026), [New eclipsing binaries from Gaia DR4 epoch photometry,
validated with ZTF and TESS — tables, validation files and code, v1.1](https://doi.org/10.5281/zenodo.25056783).
This example adapts the decision rules from `harmonic_v4e.py` to the Python
standard library. The CSVs contain selected columns of `harmonic_v4e.csv`
and `harmonic_v4e_refits.csv` in the archive's `validation/ephemeris` directory.

- `Gaia_DR4` identifies the source. `Per` is in days and `Dur_h` is in hours.
- `oe` groups cycles by parity and `m3` by remainder modulo three.
  Each group records `[hits, covered]` in `*_cycles` and
  `[relative depth, standard error]` in `*_reldepth`. The source CSV
  uses NaN for unavailable depths.
- `oe_dt_min` and `oe_dt_err_min` give the timing difference and its error
  in minutes. The triples in `oe_dt_inst` give minutes, error in minutes
  and signed significance for each instrument.

[CC BY 4.0](LICENSE) covers the adaptation and derived tables. See the
original deposit for survey credits and terms for Gaia, ZTF and TESS.

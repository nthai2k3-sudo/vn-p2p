"""Compare V2 and V3 under 6- and 12-month terms for the VHLSS profile."""

import csv
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from .analyze_guarantee import SEEDS
from .compare_budgets import VHLSS_2024, simulate, write_csv
from .params import Params


def main():
    out = Path("outputs/budget_main_analysis")
    profile = "vhlss_2024"
    six_month = Params(paired_inputs=True, household_budget_groups=VHLSS_2024, discretionary_spend=0)
    twelve_month = replace(six_month, term=12)
    with (out / "per_seed.csv").open(encoding="utf8", newline="") as handle:
        six = {
            (int(r["version"]), int(r["seed"])): r
            for r in csv.DictReader(handle)
            if r["profile"] == profile and r["scenario"] == "reference" and r["version"] in ("2", "3")
        }
    expected = {(v, s) for v in (2, 3) for s in SEEDS}
    if set(six) != expected:
        raise ValueError("The 6-month reference must contain V2 and V3 for seeds 1 through 20.")

    rows = []
    for version, seed in sorted(expected):
        reference = six[version, seed]
        result = simulate(profile, twelve_month, version, seed)
        rows.extend([
            dict(term_months=six_month.term, **{k: reference[k] for k in result}),
            dict(term_months=twelve_month.term, **result),
        ])

    metrics = tuple(rows[0])[4:]
    means, deltas = [], []
    for term in (six_month.term, twelve_month.term):
        index = {(int(r["version"]), int(r["seed"])): r for r in rows if r["term_months"] == term}
        for version in (2, 3):
            means.append(dict(
                term_months=term, version=version,
                **{k: fmean(float(index[version, s][k]) for s in SEEDS) for k in metrics},
            ))
        for seed in SEEDS:
            deltas.append(dict(
                term_months=term, seed=seed,
                **{k: float(index[3, seed][k]) - float(index[2, seed][k]) for k in metrics},
            ))
    write_csv(out / "term_comparison_per_seed.csv", rows)
    write_csv(out / "term_comparison_means.csv", means)
    write_csv(out / "term_comparison_v3_minus_v2.csv", deltas)


if __name__ == "__main__":
    main()

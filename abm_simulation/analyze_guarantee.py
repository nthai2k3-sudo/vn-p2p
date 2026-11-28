"""Run paired scenarios with common inputs and record the V3–V2 gaps."""
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from .compare_budgets import VHLSS_2024, simulate, write_csv
from .params import Params

SEEDS = range(1, 21)
SCENARIOS = {
    "reference": {},
    "stake_0": {"stake_cap": 0},
    "stake_15pct": {"stake_cap": .15},
    "borrower_ignores_guarantor_stake": {"strategic_stake_weight": 0},
    "no_strategic_borrowers": {"n_strategic": 0},
    "no_income_shock": {"shock_income_cut": 0},
    "fixed_apr_12pct": {"fixed_apr_v2_v3": .12},
}


def main():
    output = Path("outputs/budget_main_analysis")
    output.mkdir(parents=True, exist_ok=True)
    standard = Params(paired_inputs=True)
    profiles = {
        "legacy": standard,
        "vhlss_2024": replace(standard, household_budget_groups=VHLSS_2024, discretionary_spend=0),
    }
    runs, means, gaps, gap_means = [], [], [], []
    for profile, config in profiles.items():
        for scenario, overrides in SCENARIOS.items():
            grouped = {}
            versions = (1, 2, 3) if scenario == "reference" else (2, 3)
            # With stake disabled, V2 is identical to its reference scenario.
            params = replace(config, **overrides)
            for version in versions:
                series = []
                for seed in SEEDS:
                    row = simulate(profile, params, version, seed)
                    counts = ("loans", "denied_rate", "denied_liquidity",
                              "denied_collateral", "denied_affordability")
                    assert row["applications"] == sum(row[key] for key in counts)
                    series.append(dict(scenario=scenario, **row))
                grouped[version] = series
                runs.extend(series)
                keys = tuple(series[0])[4:]
                means.append(dict(
                    scenario=scenario, profile=profile, version=version,
                    **{k: round(fmean(row[k] for row in series), 6) for k in keys},
                ))
            differences = []
            for v2, v3 in zip(grouped[2], grouped[3], strict=True):
                delta = {k: v3[k] - v2[k] for k in keys}
                if scenario == "stake_0":
                    assert all(value == 0 for value in delta.values())
                differences.append(dict(scenario=scenario, profile=profile, seed=v2["seed"], **delta))
            gaps.extend(differences)
            access = [r["funded_borrowers"] for r in differences]
            gap_means.append(dict(
                scenario=scenario, profile=profile,
                seeds_fewer=sum(value < 0 for value in access),
                seeds_equal=access.count(0),
                seeds_more=sum(value > 0 for value in access),
                **{k: round(fmean(row[k] for row in differences), 6) for k in keys},
            ))
            print(f"{profile} {scenario}: V3-V2 people={fmean(access):+.2f}", flush=True)
    write_csv(output / "per_seed.csv", runs)
    write_csv(output / "means.csv", means)
    write_csv(output / "v3_minus_v2.csv", gaps)
    write_csv(output / "sensitivity.csv", gap_means)


if __name__ == "__main__":
    main()

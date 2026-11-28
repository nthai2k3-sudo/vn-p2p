"""Compare the legacy and VHLSS-based budgets without replacing old outputs."""

import csv
from pathlib import Path
from statistics import fmean

from .model import LendingModel
from .params import Params

# VHLSS 2024, tables 5.1 and 6.7. Million VND per capita per month.
VHLSS_2024 = (
    (1.5922, 1.4649),
    (3.0688, 2.1701),
    (4.4904, 2.6507),
    (6.1123, 3.2027),
    (11.8119, 4.5420),
)


def simulate(profile, params, version, seed):
    model = LendingModel(version, params, seed=seed)
    model.run()
    for key, value in model.check_invariants().items():
        if abs(value) > 1e-6:
            raise ValueError(f"{profile} V{version} seed {seed}: {key}={value}")
    final = model.history[-1]
    return {
        "profile": profile,
        "version": version,
        "seed": seed,
        "funded_borrowers": len(model.funded_borrowers),
        "loans": model.loans_cum,
        "applications": model.applications,
        "denied_rate": model.denied_rate,
        "denied_liquidity": model.denied_liquidity,
        "denied_collateral": model.denied_collateral,
        "denied_affordability": model.denied_affordability,
        "borrower_months_with_open_loan": model.borrowing_months,
        "borrower_months_excluded": model.excluded_months,
        "guaranteed_loans": model.guaranteed_loans,
        "collateral_pass_with_stake": model.collateral_pass_with_stake,
        "defaults": model.defaults_cum,
        "strategic_defaults": model.defaults_strategic,
        "npl_pct": final["npl_cum"] * 100,
        "pool_bad_debt": model.bad_debt,
        "lender_return_pct": (final["nav_per_share"] - 1) * 100,
        "low_liquidity_months": sum(
            r["tvl"] > 0 and r["liquidity"] < 0.05 * r["tvl"] for r in model.history[1:]
        ),
        "guarantor_stake_lost": model.guarantor_loss,
        "guarantor_fees": model.guarantor_fees,
        "guarantor_net": model.guarantor_fees - model.guarantor_loss,
    }


def write_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    out = Path("outputs/budget_comparison")
    out.mkdir(parents=True, exist_ok=True)
    configs = {
        "legacy": Params(),
        "vhlss_2024": Params(household_budget_groups=VHLSS_2024, discretionary_spend=0),
    }
    results = {
        (profile, version, seed): simulate(profile, params, version, seed)
        for profile, params in configs.items()
        for version in (1, 2, 3)
        for seed in (*range(1, 11), 42)
    }
    keys = tuple(next(iter(results.values())))[3:]
    averages = [
        dict(profile=profile, version=version, **{
            k: round(fmean(results[profile, version, s][k] for s in range(1, 11)), 4)
            for k in keys
        })
        for profile in configs
        for version in (1, 2, 3)
    ]
    differences = [
        dict(profile=profile, seed=seed, **{
            k: results[profile, 3, seed][k] - results[profile, 2, seed][k]
            for k in keys
        })
        for profile in configs
        for seed in (*range(1, 11), 42)
    ]
    write_csv(out / "per_seed.csv", list(results.values()))
    write_csv(out / "means.csv", averages)
    write_csv(out / "v3_minus_v2.csv", differences)


if __name__ == "__main__":
    main()

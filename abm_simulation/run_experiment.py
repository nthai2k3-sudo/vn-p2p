"""Chạy V1/V2/V3 cùng seed + cú sốc tháng 30-35. Ghi outputs/*.csv và dashboard PNG."""
from __future__ import annotations

import os
import sys

import pandas as pd

from .model import LendingModel
from .params import Params

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs")


def run_all(seed: int = 42, params: Params | None = None):
    rows, models = [], {}
    for v in (1, 2, 3):
        m = LendingModel(v, params, seed=seed)
        m.run()
        models[v] = m
        rows += m.history
    return pd.DataFrame(rows), models


def summarize(df: pd.DataFrame, shock=(30, 35)) -> pd.DataFrame:
    out = []
    for v, g in df.groupby("version"):
        g = g.set_index("month")
        last = g.loc[g.index.max()]
        out.append({
            "version": f"V{v}",
            "tvl_m60": last.tvl, "liquidity_m60": last.liquidity, "debt_m60": last.debt,
            "npl_cum_m29": g.loc[shock[0] - 1, "npl_cum"], "npl_cum_m60": last.npl_cum,
            "peak_npl_current": g.npl_current.max(),
            "avg_utilization": g.utilization[1:].mean(),
            "months_liquidity_below_5pct": int(((g.liquidity / g.tvl.clip(lower=1e-9)) < 0.05)[1:].sum()),
            "nav_per_share_m60": last.nav_per_share,
            "lender_return_pct": (last.nav_per_share - 1) * 100,
            "guarantor_loss": last.guarantor_loss,
            "defaults": int(last.defaults_cum), "defaults_strategic": int(last.defaults_strategic),
            "bad_debt": last.bad_debt, "withdraw_unmet": last.withdraw_unmet,
            "avg_borrow_apr": g.avg_borrow_apr[g.avg_borrow_apr > 0].mean(),
        })
    return pd.DataFrame(out).round(4)


def multi_seed(n: int = 10, params: Params | None = None) -> pd.DataFrame:
    parts = []
    for s in range(1, n + 1):
        df, _ = run_all(s, params)
        t = summarize(df)
        t["seed"] = s
        parts.append(t)
    all_ = pd.concat(parts)
    cols = ["npl_cum_m60", "lender_return_pct", "avg_utilization", "months_liquidity_below_5pct", "guarantor_loss"]
    return all_.groupby("version")[cols].agg(["mean", "std"]).round(3)


def plot(df: pd.DataFrame, path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(2, 2, figsize=(13, 8))
    col = {1: "#d1495b", 2: "#2e86ab", 3: "#3fa34d"}
    spec = [("tvl", "TVL (triệu VNĐ)", 1), ("npl_cum", "NPL tích lũy (%)", 100),
            ("utilization", "Utilization U = B/(C+B) (%)", 100), ("nav_per_share", "Giá trị 1 cổ phần pool (lợi nhuận người cho vay)", 1)]
    for a, (k, t, mult) in zip(ax.flat, spec):
        for v, g in df.groupby("version"):
            a.plot(g.month, g[k] * mult, label=f"V{v}", color=col[v])
        a.axvspan(30, 35, color="grey", alpha=0.15)
        a.set_title(t); a.set_xlabel("Tháng"); a.grid(alpha=0.3)
    ax[1, 1].axhline(1, color="k", lw=0.8, ls="--")
    ax[0, 0].legend()
    fig.suptitle("V1 vs V2 vs V3 (vùng xám = cú sốc thu nhập). Tín dụng đen giả định: 180–360%/năm")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    df, models = run_all()
    df.to_csv(os.path.join(OUT, "monthly_results.csv"), index=False)
    s = summarize(df)
    s.to_csv(os.path.join(OUT, "summary.csv"), index=False)
    plot(df, os.path.join(OUT, "comparison_dashboard.png"))
    for v, m in models.items():
        print(f"V{v} kiểm tra bất biến:", m.check_invariants())
    print(s.T.to_string())
    if "--multi" in sys.argv:
        mt = multi_seed()
        mt.to_csv(os.path.join(OUT, "multi_seed_summary.csv"))
        print("\nTrung bình 10 seed:\n", mt.to_string())


if __name__ == "__main__":
    main()

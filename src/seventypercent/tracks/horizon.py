"""Track 3. How far ahead are market prices informative, and does calibration drift with horizon?

Uses every dated probability in ForecastBench (freeze values and later horizon
values), grouped by days left until the market resolved. Intervals resample
whole markets, because one market contributes several rows.

Comparing horizon bins across all markets mixes two things: prices sharpening
as resolution nears, and different kinds of question living at different
horizons. The within-market comparison removes the second: for markets
observed at least twice, it compares each market's earliest and latest price.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results, stats
from ..schema import validate
from ..sources import forecastbench as fb

EDGES = (0, 7, 30, 90, 180, 10_000)
LABELS = ("under 7 days", "7 to 30 days", "30 to 90 days", "90 to 180 days", "180 days or more")
N_BOOT = 1000


def by_bin(obs: pd.DataFrame, n_boot: int = N_BOOT, seed: int = 0) -> list[dict]:
    obs = obs.assign(bin=pd.cut(obs["days_to_resolution"], EDGES, right=False, labels=LABELS))
    rows = []
    for lab in LABELS:
        d = obs[obs["bin"] == lab]
        if len(d) < 30:
            continue
        p, y = d["p"].to_numpy(), d["y"].to_numpy()
        codes, uniq = pd.factorize(d["platform"] + ":" + d["market_id"])
        members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
        draws = stats.fast_index_bootstrap(len(uniq), n_boot, seed)
        bb, sb = np.empty(n_boot), np.empty(n_boot)
        for i, pick in enumerate(draws):
            idx = np.concatenate([members[j] for j in pick])
            bb[i] = stats.brier(p[idx], y[idx])
            sb[i] = stats.recalibration(p[idx], y[idx]).b
        rows.append({
            "bin": lab, "n_obs": len(d), "n_markets": len(uniq), "brier": stats.brier(p, y),
            "brier_ci": stats.ci(bb), "b": stats.recalibration(p, y).b, "b_ci": stats.ci(sb),
            "ece": stats.ece(p, y), "yes_rate": float(y.mean()),
        })
    return rows


def within_market(obs: pd.DataFrame, n_boot: int = N_BOOT, seed: int = 0) -> dict:
    g = obs.sort_values("t_obs").groupby(["platform", "market_id"])
    early, late = g.head(1).set_index(["platform", "market_id"]), g.tail(1).set_index(["platform", "market_id"])
    both = early.join(late, lsuffix="_e", rsuffix="_l")
    both = both[both["t_obs_e"] < both["t_obs_l"]]
    de = (both["p_e"] - both["y_e"]) ** 2
    dl = (both["p_l"] - both["y_l"]) ** 2
    diff = (dl - de).to_numpy()
    rng = np.random.default_rng(seed)
    bs = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(n_boot)])
    return {
        "n": int(len(both)),
        "brier_early": float(de.mean()), "brier_late": float(dl.mean()),
        "diff": float(diff.mean()), "diff_ci": stats.ci(bs),
        "median_days_early": float(both["days_to_resolution_e"].median()),
        "median_days_late": float(both["days_to_resolution_l"].median()),
        "share_moved_toward_outcome": float(((both["p_l"] - both["p_e"]) * (2 * both["y_e"] - 1) > 0).mean()),
        "share_unchanged": float((both["p_l"] == both["p_e"]).mean()),
    }


def run(write: bool = True) -> dict:
    obs = validate(fb.observations())
    values, detail = {}, {}
    for scope in ("all", "polymarket", "manifold"):
        d = obs if scope == "all" else obs[obs["platform"] == scope]
        rows = by_bin(d)
        detail[scope] = {"bins": rows, "within": within_market(d)}
        for r in rows:
            k = r["bin"].replace(" ", "_")
            values[f"{scope}_{k}_n_obs"] = r["n_obs"]
            values[f"{scope}_{k}_n_markets"] = r["n_markets"]
            values[f"{scope}_{k}_brier"] = r["brier"]
            values[f"{scope}_{k}_b"] = r["b"]
            values[f"{scope}_{k}_b_ci_low"], values[f"{scope}_{k}_b_ci_high"] = r["b_ci"]
        w = detail[scope]["within"]
        for k in ("n", "brier_early", "brier_late", "diff", "median_days_early", "median_days_late",
                  "share_moved_toward_outcome", "share_unchanged"):
            values[f"{scope}_within_{k}"] = w[k]
        values[f"{scope}_within_diff_ci_low"], values[f"{scope}_within_diff_ci_high"] = w["diff_ci"]
    if write:
        results.write("horizon", values, "observed", "All dated ForecastBench probabilities; market bootstrap.")
        results.report("track3_horizon", render(detail))
        figure(detail, results.FIGURES / "track3_horizon.png")
    return {"values": values, "detail": detail}


def figure(detail: dict, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    for scope, c in (("polymarket", "#1f5fa8"), ("manifold", "#c0392b")):
        rows = detail[scope]["bins"]
        x = np.arange(len(rows))
        axes[0].plot(x, [r["brier"] for r in rows], "o-", color=c, label=scope)
        axes[0].set_xticks(x, [r["bin"] for r in rows], fontsize=7)
        axes[1].errorbar(x, [r["b"] for r in rows], yerr=[[r["b"] - r["b_ci"][0] for r in rows],
                                                          [r["b_ci"][1] - r["b"] for r in rows]],
                         fmt="o-", color=c, capsize=3, label=scope)
        axes[1].set_xticks(x, [r["bin"] for r in rows], fontsize=7)
    axes[0].set_ylabel("Brier score")
    axes[1].axhline(1, color="#999", ls="--", lw=1)
    axes[1].set_ylabel("calibration slope b (>1: longshots overpriced)")
    for ax in axes:
        ax.set_xlabel("time left until resolution")
        ax.legend(fontsize=8)
    fig.suptitle("Track 3: accuracy and calibration by horizon (market bootstrap)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def render(detail: dict) -> str:
    L = ["# Track 3: horizon", "", "Generated by `seventypercent horizon`. Every figure is in `results/horizon.json`.", ""]
    for scope, d in detail.items():
        L += [f"## {scope}", "", "| Time left | Observations | Markets | Brier [95% CI] | b [95% CI] | ECE |",
              "|---|---:|---:|---|---|---:|"]
        for r in d["bins"]:
            L.append(f"| {r['bin']} | {r['n_obs']:,} | {r['n_markets']:,} | {r['brier']:.3f} "
                     f"[{r['brier_ci'][0]:.3f}, {r['brier_ci'][1]:.3f}] | {r['b']:.2f} "
                     f"[{r['b_ci'][0]:.2f}, {r['b_ci'][1]:.2f}] | {r['ece']:.3f} |")
        w = d["within"]
        L += ["", f"Within-market: {w['n']:,} markets observed at least twice. Earliest price (median "
              f"{w['median_days_early']:.0f} days out) Brier {w['brier_early']:.3f}; latest price (median "
              f"{w['median_days_late']:.0f} days out) Brier {w['brier_late']:.3f}. Change {w['diff']:+.3f} "
              f"[{w['diff_ci'][0]:+.3f}, {w['diff_ci'][1]:+.3f}]. {w['share_moved_toward_outcome']:.1%} of prices "
              f"moved toward the eventual outcome; {w['share_unchanged']:.1%} did not move.", ""]
    L += ["![horizon](figures/track3_horizon.png)", ""]
    return "\n".join(L)

"""Track 2. Are longshots overpriced? (the favourite-longshot bias)

Two measures on the same one-row-per-market sample as track 1:

1. The calibration slope ``b`` from ``logit P(y) = a + b logit(p)``. ``b > 1``
   is the favourite-longshot pattern (prices too close to 50%); ``b < 1`` is
   overconfidence. Interval: market bootstrap.
2. What a naive bettor would have earned per dollar, before any fee or spread,
   buying YES on every market priced under 15% (longshots) or over 85%
   (favourites) at its first observed price: ``mean(y / p) - 1``. A negative
   longshot return with a positive favourite return is the bias in money terms.

The same slope is then fit on Kalshi and Metaculus from the Anthral dataset,
whose price is a lifetime time-weighted average (TWAP), resampled by event.
That sample is a robustness check on a different price definition, not a
replacement for the point-in-time sample.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results, stats
from ..schema import validate
from ..sources import anthral
from ..sources import forecastbench as fb

PLATFORMS = ("polymarket", "manifold", "metaculus", "infer")
LONGSHOT, FAVOURITE = 0.15, 0.85
N_BOOT = 2000


def slope_with_ci(d: pd.DataFrame, cluster: str, n_boot: int = N_BOOT, seed: int = 0) -> dict:
    p, y = d["p"].to_numpy(), d["y"].to_numpy()
    fit = stats.recalibration(p, y)
    codes, uniq = pd.factorize(d[cluster])
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    draws = stats.fast_index_bootstrap(len(uniq), n_boot, seed)
    bs = np.empty(n_boot)
    for i, pick in enumerate(draws):
        idx = np.concatenate([members[j] for j in pick])
        bs[i] = stats.recalibration(p[idx], y[idx]).b
    lo, hi = stats.ci(bs)
    return {"a": fit.a, "b": fit.b, "b_ci": (lo, hi), "share_b_gt_1": float((bs > 1).mean()), "n": len(d),
            "clusters": len(uniq)}


def naive_returns(d: pd.DataFrame, n_boot: int = N_BOOT, seed: int = 0) -> dict:
    out = {}
    rng = np.random.default_rng(seed)
    for name, mask in (("longshot", d["p"] < LONGSHOT), ("favourite", d["p"] > FAVOURITE)):
        s = d[mask & (d["p"] > 0)]
        if len(s) == 0:
            continue
        r = (s["y"] / s["p"] - 1).to_numpy()
        bs = np.array([r[rng.integers(0, len(r), len(r))].mean() for _ in range(n_boot)])
        out[name] = {"n": len(s), "return": float(r.mean()), "ci": stats.ci(bs), "price": float(s["p"].mean()),
                     "freq": float(s["y"].mean())}
    return out


def run(write: bool = True) -> dict:
    first = fb.first_observation(validate(fb.observations()))
    first = first.assign(cluster=first["platform"] + ":" + first["market_id"])
    values, detail = {}, {}
    for plat in PLATFORMS:
        d = first[first["platform"] == plat]
        s = slope_with_ci(d, "cluster")
        r = naive_returns(d)
        detail[plat] = {"slope": s, "returns": r}
        values[f"{plat}_b"] = s["b"]
        values[f"{plat}_a"] = s["a"]
        values[f"{plat}_b_ci_low"], values[f"{plat}_b_ci_high"] = s["b_ci"]
        values[f"{plat}_share_b_gt_1"] = s["share_b_gt_1"]
        for name, x in r.items():
            values[f"{plat}_{name}_n"] = x["n"]
            values[f"{plat}_{name}_return"] = x["return"]
            values[f"{plat}_{name}_return_ci_low"], values[f"{plat}_{name}_return_ci_high"] = x["ci"]
            values[f"{plat}_{name}_price"] = x["price"]
            values[f"{plat}_{name}_freq"] = x["freq"]

    # Real money pooled vs play money, on the point-in-time sample.
    real = first[first["money"] == "real"]
    play = first[first["money"] == "play"]
    values["real_b"] = slope_with_ci(real, "cluster")["b"]
    values["play_b"] = slope_with_ci(play, "cluster")["b"]

    # Robustness: Kalshi and Metaculus lifetime TWAP (Anthral), resampled by event.
    tw = validate(anthral.observations())
    for plat in ("kalshi", "metaculus"):
        d = tw[tw["platform"] == plat]
        s = slope_with_ci(d, "event_id", n_boot=1000)
        detail[f"twap_{plat}"] = s
        values[f"twap_{plat}_n"] = s["n"]
        values[f"twap_{plat}_events"] = s["clusters"]
        values[f"twap_{plat}_b"] = s["b"]
        values[f"twap_{plat}_b_ci_low"], values[f"twap_{plat}_b_ci_high"] = s["b_ci"]
    values["twap_min"] = float(tw["p"].min())
    values["twap_max"] = float(tw["p"].max())

    if write:
        results.write("longshot", values, "observed",
                      "Calibration slope with market (ForecastBench) or event (Anthral) bootstrap; naive returns "
                      "before fees and spreads.")
        results.FIGURES.mkdir(parents=True, exist_ok=True)
        figure(first, detail, results.FIGURES / "track2_slopes.png")
        results.report("track2_longshot", render(detail, values))
    return {"values": values, "detail": detail}


def figure(first: pd.DataFrame, detail: dict, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.5, 5.2))
    xs = np.linspace(0.01, 0.99, 200)
    ax.plot(xs, xs, color="#999", ls="--", lw=1, label="calibrated")
    colours = {"polymarket": "#1f5fa8", "manifold": "#c0392b", "metaculus": "#27ae60", "infer": "#8e44ad"}
    for plat, c in colours.items():
        s = detail[plat]["slope"]
        fx = 1 / (1 + np.exp(-(s["a"] + s["b"] * stats.logit(xs))))
        ax.plot(xs, fx, color=c, lw=2, label=f"{plat}: b = {s['b']:.2f} [{s['b_ci'][0]:.2f}, {s['b_ci'][1]:.2f}]")
    ax.set_xlabel("market price")
    ax.set_ylabel("fitted chance of YES")
    ax.set_title("Track 2: fitted recalibration curves (b > 1: longshots overpriced)", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def render(detail: dict, v: dict) -> str:
    L = [
        "# Track 2: the favourite-longshot bias",
        "",
        "Generated by `seventypercent longshot`. Every figure is in `results/longshot.json`.",
        "",
        "Calibration slope `b` in `logit P(YES) = a + b logit(price)`, one observation per market. `b > 1`: "
        "longshots win less often and favourites more often than priced. Interval: 2,000 market bootstrap draws.",
        "",
        "| Platform | Markets | a | b [95% CI] | Share of draws with b > 1 |",
        "|---|---:|---:|---|---:|",
    ]
    for plat in PLATFORMS:
        s = detail[plat]["slope"]
        L.append(f"| {plat} | {s['n']:,} | {s['a']:.2f} | {s['b']:.2f} [{s['b_ci'][0]:.2f}, {s['b_ci'][1]:.2f}] | "
                 f"{s['share_b_gt_1']:.2f} |")
    L += [
        "",
        f"Pooled real money (Polymarket): b = {v['real_b']:.2f}. Pooled play money (Manifold): b = {v['play_b']:.2f}.",
        "",
        "## What a naive bettor would have made",
        "",
        f"Buy YES at the first observed price on every market under {LONGSHOT:.0%} (longshots) or over "
        f"{FAVOURITE:.0%} (favourites). Return per dollar staked, before fees, spreads and the cost of capital. "
        "Interval: market bootstrap.",
        "",
        "| Platform | Bet | Markets | Mean price | Resolved YES | Return per $1 [95% CI] |",
        "|---|---|---:|---:|---:|---|",
    ]
    for plat in PLATFORMS:
        for name, x in detail[plat]["returns"].items():
            L.append(f"| {plat} | {name} | {x['n']} | {x['price']:.3f} | {x['freq']:.3f} | "
                     f"{x['return']:+.1%} [{x['ci'][0]:+.1%}, {x['ci'][1]:+.1%}] |")
    L += [
        "",
        "## Robustness: lifetime average prices on Kalshi and Metaculus (Anthral)",
        "",
        "A different price definition: the time-weighted average over each market's life, which mixes early "
        "prices with prices set after the answer was largely known. The dataset also restricts it to "
        f"[{v['twap_min']:.2f}, {v['twap_max']:.2f}], so it cannot speak to extreme longshots. Interval: "
        "1,000 event bootstrap draws.",
        "",
        "| Platform | Markets | Events | b [95% CI] |",
        "|---|---:|---:|---|",
    ]
    for plat in ("kalshi", "metaculus"):
        s = detail[f"twap_{plat}"]
        L.append(f"| {plat} | {s['n']:,} | {s['clusters']:,} | {s['b']:.2f} [{s['b_ci'][0]:.2f}, {s['b_ci'][1]:.2f}] |")
    L += ["", "![slopes](figures/track2_slopes.png)", ""]
    return "\n".join(L)

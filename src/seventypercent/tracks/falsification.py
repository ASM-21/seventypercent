"""Track 8. Try to break the headlines of tracks 1 and 2.

The two claims under attack:

* Polymarket's prices are consistent with calibration (ECE within what
  calibrated prices would show at the same sample size), Manifold's are not.
* Both venues show the favourite-longshot pattern (slope b > 1).

Each attack changes one analyst choice or one sample definition and re-runs
both. A headline survives an attack if its direction holds and, for b, the
95% interval still excludes 1.

1. Resolution selection. Only resolved markets are scored. Restrict to markets
   whose scheduled close fell at least 180 days before the last resolution
   set, where nearly every market has had time to resolve.
2. Observation unit: first, last, a random one, or every observation of each
   market (market bootstrap).
3. Logit clipping at 0.5%, 1%, 2% and 5%.
4. ECE bin edges: the default uneven bins, ten equal bins, five equal bins.
5. Families of near-identical questions ("... in week 12", "... in week 13")
   resampled together, by question text with numbers removed.
6. Prices under 2% or over 98% removed.
7. Early half vs late half of the sample by observation date.
8. A synthetic check on lifetime average prices (TWAP): simulated markets whose
   prices are calibrated at every moment, scored at their TWAP. If the TWAP
   alone pushes b above 1, then a TWAP-based b > 1 (track 2's Kalshi and
   Metaculus robustness rows) is not evidence of the bias.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy.stats import norm

from .. import results, stats
from ..schema import validate
from ..sources import forecastbench as fb
from .longshot import slope_with_ci

PLATFORMS = ("polymarket", "manifold")
N_BOOT = 1000
N_NULL = 1000
CLIPS = (0.005, 0.01, 0.02, 0.05)
BINSETS = {"default": stats.BINS, "ten_equal": tuple(np.linspace(0, 1, 11)), "five_equal": tuple(np.linspace(0, 1, 6))}
SETTLE_DAYS = 180


def ece_test(p, y, bins=stats.BINS, n_null: int = N_NULL, seed: int = 1) -> dict:
    p, y = np.asarray(p), np.asarray(y)
    rng = np.random.default_rng(seed)
    e = stats.ece(p, y, bins)
    null = np.array([stats.ece(p, rng.random(len(p)) < p, bins) for _ in range(n_null)])
    return {"ece": e, "null_p95": float(np.percentile(null, 95)), "p": float((null >= e).mean())}


def family(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[0-9][0-9.,]*[0-9]|[0-9]", "#", str(text).lower())).strip()


def attack(d: pd.DataFrame, cluster: str = "market_id", clip: float = stats.CLIP, bins=stats.BINS) -> dict:
    old = stats.CLIP
    stats.CLIP = clip
    try:
        p, y = d["p"].to_numpy(), d["y"].to_numpy()
        fit = stats.recalibration(p, y, clip=clip)
        codes, uniq = pd.factorize(d[cluster])
        members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
        bs = np.empty(N_BOOT)
        for i, pick in enumerate(stats.fast_index_bootstrap(len(uniq), N_BOOT, 0)):
            idx = np.concatenate([members[j] for j in pick])
            bs[i] = stats.recalibration(p[idx], y[idx], clip=clip).b
    finally:
        stats.CLIP = old
    lo, hi = stats.ci(bs)
    e = ece_test(p, y, bins) if d[cluster].is_unique else {"ece": stats.ece(p, y, bins), "null_p95": np.nan, "p": np.nan}
    return {"n": int(len(d)), "clusters": int(len(uniq)), "b": fit.b, "b_lo": lo, "b_hi": hi,
            "ece": e["ece"], "ece_p": e["p"]}


def twap_simulation(n: int = 20_000, steps: int = 100, seed: int = 0) -> dict:
    """Calibrated martingale prices; slope b at the first price, mid-path, and the lifetime TWAP."""
    rng = np.random.default_rng(seed)
    c = rng.normal(0, 1.0, n) * np.sqrt(steps) * 0.8
    W = np.hstack([np.zeros((n, 1)), np.cumsum(rng.normal(0, 1, (n, steps)), 1)])
    rem = np.maximum(steps - np.arange(steps + 1), 1e-9)
    P = norm.cdf((W - c[:, None]) / np.sqrt(rem))
    y = (W[:, -1] > c).astype(int)
    tw = P[:, :-1].mean(1)
    out = {"n": n, "b_first": stats.recalibration(P[:, 0], y).b, "b_mid": stats.recalibration(P[:, steps // 2], y).b,
           "b_twap": stats.recalibration(tw, y).b}
    keep = (tw >= 0.10) & (tw <= 0.90)
    out["b_twap_clipped_10_90"] = stats.recalibration(tw[keep], y[keep]).b
    out["share_kept_10_90"] = float(keep.mean())
    return out


def run(write: bool = True) -> dict:
    obs = validate(fb.observations())
    q = fb.questions().drop_duplicates(["platform", "market_id"])[["platform", "market_id", "question", "close"]]
    obs = obs.merge(q, on=["platform", "market_id"], how="left")
    obs["family"] = obs["platform"] + ":" + obs["question"].map(family)
    out, _ = fb.resolutions()
    last_set = pd.Timestamp(max(p.rsplit("/", 1)[-1][:10] for p in fb._files("resolution_sets")))
    sampled = q.merge(out[["platform", "market_id", "y"]], on=["platform", "market_id"], how="left")
    rng = np.random.default_rng(0)

    rows, values = [], {}

    def add(plat, name, r):
        rows.append({"platform": plat, "attack": name, **r})
        for k in ("n", "b", "b_lo", "b_hi", "ece", "ece_p"):
            values[f"{plat}_{name}_{k}"] = r[k]

    for plat in PLATFORMS:
        o = obs[obs["platform"] == plat].sort_values("t_obs")
        first = o.groupby("market_id", as_index=False).head(1)
        add(plat, "baseline", attack(first))
        # 1. resolution selection
        early = sampled[(sampled["platform"] == plat) & (sampled["close"] <= last_set - pd.Timedelta(days=SETTLE_DAYS))]
        values[f"{plat}_settled_window_sampled"] = int(len(early))
        values[f"{plat}_settled_window_resolved_share"] = float(early["y"].notna().mean()) if len(early) else np.nan
        add(plat, "closed_180d_before_data_end", attack(first[first["market_id"].isin(early["market_id"])]))
        # 2. observation unit
        add(plat, "last_observation", attack(o.groupby("market_id", as_index=False).tail(1)))
        rand = o.sample(frac=1, random_state=int(rng.integers(1 << 31))).groupby("market_id", as_index=False).head(1)
        add(plat, "random_observation", attack(rand))
        add(plat, "all_observations", attack(o))
        # 3. clipping
        for c in CLIPS:
            if c != stats.CLIP:
                add(plat, f"clip_{c}", attack(first, clip=c))
        # 4. bins
        for name, bins in BINSETS.items():
            if name != "default":
                add(plat, f"bins_{name}", attack(first, bins=bins))
        # 5. question families
        r = attack(first, cluster="family")
        r["ece_p"] = values[f"{plat}_baseline_ece_p"]
        add(plat, "cluster_by_family", r)
        values[f"{plat}_families"] = r["clusters"]
        # 6. extremes
        add(plat, "drop_below_2pct_above_98pct", attack(first[first["p"].between(0.02, 0.98)]))
        # 7. time split
        mid = first["t_obs"].median()
        add(plat, "early_half", attack(first[first["t_obs"] <= mid]))
        add(plat, "late_half", attack(first[first["t_obs"] > mid]))

    tab = pd.DataFrame(rows)
    for plat in PLATFORMS:
        t = tab[(tab["platform"] == plat) & (tab["attack"] != "baseline")]
        values[f"{plat}_attacks"] = int(len(t))
        values[f"{plat}_attacks_b_above_1"] = int((t["b"] > 1).sum())
        values[f"{plat}_attacks_ci_excludes_1"] = int((t["b_lo"] > 1).sum())
        values[f"{plat}_b_min"], values[f"{plat}_b_max"] = float(t["b"].min()), float(t["b"].max())
        e = t["ece_p"].dropna()
        values[f"{plat}_ece_attacks"] = int(len(e))
        values[f"{plat}_ece_attacks_p_below_05"] = int((e < 0.05).sum())
    sim = twap_simulation()
    if write:
        results.write("falsification", values, "observed",
                      "Tracks 1 and 2 headlines re-run under each alternative choice; market or family bootstrap.")
        results.write("twap_simulation", {f"sim_{k}": v for k, v in sim.items()}, "synthetic",
                      "Simulated calibrated martingale prices. Not data; used only to interpret TWAP slopes.")
        results.report("track8_falsification", render(tab, values, sim))
    return {"values": values, "table": tab, "sim": sim}


def render(tab: pd.DataFrame, v: dict, sim: dict) -> str:
    L = [
        "# Track 8: trying to break tracks 1 and 2",
        "",
        "Generated by `seventypercent falsify`. Figures are in `results/falsification.json`; the simulation in "
        "`results/twap_simulation.json` is synthetic and labelled so.",
        "",
        "Each row changes one choice. b is the calibration slope (above 1: longshots overpriced) with a 95% "
        "bootstrap interval. ECE p is the share of simulated calibrated samples with ECE at least as large; "
        "small means miscalibrated beyond noise. Rows with several observations per market have no ECE test.",
        "",
    ]
    for plat in PLATFORMS:
        L += [f"## {plat}", "",
              f"Markets sampled with a scheduled close at least {SETTLE_DAYS} days before the data ends: "
              f"{v[f'{plat}_settled_window_sampled']:,}, of which {v[f'{plat}_settled_window_resolved_share']:.0%} "
              "resolved.", "",
              "| Attack | n | b [95% CI] | ECE | ECE p |", "|---|---:|---|---:|---:|"]
        for _, r in tab[tab["platform"] == plat].iterrows():
            ep = "" if pd.isna(r["ece_p"]) else f"{r['ece_p']:.3f}"
            L.append(f"| {r['attack'].replace('_', ' ')} | {r['n']:,} | {r['b']:.2f} [{r['b_lo']:.2f}, {r['b_hi']:.2f}] "
                     f"| {r['ece']:.3f} | {ep} |")
        L += ["", f"b stays above 1 in {v[f'{plat}_attacks_b_above_1']} of {v[f'{plat}_attacks']} attacks "
              f"(range {v[f'{plat}_b_min']:.2f} to {v[f'{plat}_b_max']:.2f}); its interval excludes 1 in "
              f"{v[f'{plat}_attacks_ci_excludes_1']}. ECE is beyond noise (p < 0.05) in "
              f"{v[f'{plat}_ece_attacks_p_below_05']} of {v[f'{plat}_ece_attacks']} tested attacks.", ""]
    L += [
        "## Lifetime average prices manufacture the bias",
        "",
        f"Synthetic, not data. {sim['n']:,} simulated markets whose price is exactly calibrated at every moment. "
        f"Slope at the first price: {sim['b_first']:.2f}. At the midpoint: {sim['b_mid']:.2f}. At the lifetime "
        f"average: {sim['b_twap']:.2f}; restricted to averages between 10% and 90% as in the Anthral column: "
        f"{sim['b_twap_clipped_10_90']:.2f}.",
        "",
        "Averaging a price over its life mixes early, uninformed prices into the score, which pulls the average "
        "toward 50% while the outcome stays 0 or 1. That alone gives b well above 1. Track 2's TWAP slopes for "
        "Kalshi and Metaculus are therefore not evidence of a favourite-longshot bias, and Metaculus's "
        "point-in-time slope below 1 is the better guide for that platform.",
        "",
    ]
    return "\n".join(L)

"""Track 13. Do prices underreact? If a market has been rising, does it keep rising?

The folk claim is momentum: a price that moved is still catching up with the
news, so the direction of the last move predicts the outcome beyond the
current price. Under efficient prices, once the current price is known, the
last move carries no further information.

The test is a logistic regression of the outcome on the current price and the
last move, both on the log-odds scale:

    logit P(y) = a + b logit(p_now) + c (logit(p_now) - logit(p_before))

c > 0 means underreaction (momentum), c < 0 overreaction (reversal), c = 0 is
what efficient prices predict. b is the calibration slope of earlier tracks,
which absorbs the longshot pattern, so a move toward a cheap price is not
confused with cheap prices being overpriced.

Two samples, independent of each other:

* ForecastBench: consecutive observations of the same question, mostly 14
  days apart. Polymarket and Manifold are the markets; Metaculus (a community
  forecast, not a market) is reported apart. INFER, with 33 questions, is left
  out: its fit does not converge in a usable share of resamples. Market bootstrap.
* Marketlens's Polymarket books: the midpoint at a quarter and at half of each
  market's recorded life, mostly hours apart. Event bootstrap.

* Kalshi's 15-minute crypto windows (15 days, track 10's sample): the midpoint
  at a quarter and at half of each window's life, 675 and 450 seconds before
  close. Slot bootstrap. This sample was added in version 0.6 to test the
  mid-range lead below out of sample, under the rules fixed in
  docs/preregistration-momentum-kalshi.md before any figure was computed. As
  pre-registered, outcomes use the label rule track 10 had at that time
  (windows finishing within 1 basis point of the strike dropped); the result
  under track 10's current label is reported beside it.

A second, model-free view: within each tenth of the current price, the outcome
rate minus the price for markets that rose, minus the same for markets that
fell, averaged over the tenths.

The binned view gives each tenth equal weight, and its positive tilt came from
the middle tenths. So the middle (current price 30% to 70%) is reported on its
own. That cut was chosen after looking at the tenths: it is exploratory, and c
is the test this track set out to run.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results, stats
from ..sources import forecastbench as fb
from ..sources import kalshi_crypto as kc
from ..sources import marketlens as ml

CLIP = 0.01
N_BOOT = 2000
MARKETS = ("polymarket", "manifold")


def fit(p_now: np.ndarray, p_before: np.ndarray, y: np.ndarray, iters: int = 60) -> np.ndarray:
    """Logistic regression of y on logit(p_now) and the change in logit; returns (a, b, c)."""
    x1 = stats.logit(p_now, CLIP)
    x2 = x1 - stats.logit(p_before, CLIP)
    X = np.column_stack([np.ones_like(x1), x1, x2])
    y = np.asarray(y, float)
    beta = np.array([0.0, 1.0, 0.0])
    for _ in range(iters):
        mu = 1 / (1 + np.exp(-(X @ beta)))
        w = np.clip(mu * (1 - mu), 1e-9, None)
        step = np.linalg.solve(X.T @ (X * w[:, None]) + 1e-9 * np.eye(3), X.T @ (y - mu))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta


def binned_gap(p_now: np.ndarray, p_before: np.ndarray, y: np.ndarray) -> float:
    """Mean over price tenths of (y - p | rose) - (y - p | fell), over tenths that have both."""
    bins = np.minimum((p_now * 10).astype(int), 9)
    up, dn = p_now > p_before, p_now < p_before
    gaps = []
    for k in range(10):
        a, b = (bins == k) & up, (bins == k) & dn
        if a.any() and b.any():
            gaps.append((y[a] - p_now[a]).mean() - (y[b] - p_now[b]).mean())
    return float(np.mean(gaps)) if gaps else float("nan")


MID = (0.3, 0.7)


def mid_gap(p_now: np.ndarray, p_before: np.ndarray, y: np.ndarray) -> float:
    """(y - p | rose) - (y - p | fell) for current prices in the middle of the range, pooled."""
    m = (p_now >= MID[0]) & (p_now < MID[1])
    up, dn = m & (p_now > p_before), m & (p_now < p_before)
    if not (up.any() and dn.any()):
        return float("nan")
    return float((y[up] - p_now[up]).mean() - (y[dn] - p_now[dn]).mean())


def analyse(d: pd.DataFrame, cluster: str, pre: str, v: dict, seed: int = 0) -> None:
    p, q, y = (d[k].to_numpy(float) for k in ("p_now", "p_before", "y"))
    codes, uniq = pd.factorize(d[cluster])
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    a, b, c = fit(p, q, y)
    cs, bs, gs, ms = [], [], [], []
    for pick in stats.fast_index_bootstrap(len(uniq), N_BOOT, seed):
        i = np.concatenate([members[j] for j in pick])
        f = fit(p[i], q[i], y[i])
        bs.append(f[1])
        cs.append(f[2])
        gs.append(binned_gap(p[i], q[i], y[i]))
        ms.append(mid_gap(p[i], q[i], y[i]))
    v[f"{pre}_n"], v[f"{pre}_clusters"] = int(len(d)), int(len(uniq))
    v[f"{pre}_rose"], v[f"{pre}_fell"] = int((p > q).sum()), int((p < q).sum())
    v[f"{pre}_b"], (v[f"{pre}_b_ci_low"], v[f"{pre}_b_ci_high"]) = float(b), stats.ci(np.array(bs))
    v[f"{pre}_c"], (v[f"{pre}_c_ci_low"], v[f"{pre}_c_ci_high"]) = float(c), stats.ci(np.array(cs))
    v[f"{pre}_gap"] = binned_gap(p, q, y)
    v[f"{pre}_gap_ci_low"], v[f"{pre}_gap_ci_high"] = stats.ci(np.array(gs)[np.isfinite(gs)])
    mid = (p >= MID[0]) & (p < MID[1]) & (p != q)
    v[f"{pre}_mid_n"] = int(mid.sum())
    v[f"{pre}_mid_gap"] = mid_gap(p, q, y)
    v[f"{pre}_mid_gap_ci_low"], v[f"{pre}_mid_gap_ci_high"] = stats.ci(np.array(ms)[np.isfinite(ms)])
    v[f"{pre}_median_abs_move"] = float(np.median(np.abs(p - q)))


def forecastbench_pairs() -> pd.DataFrame:
    o = fb.observations().sort_values("t_obs")
    o["p_before"] = o.groupby(["platform", "market_id"])["p"].shift()
    o["days"] = o.groupby(["platform", "market_id"])["t_obs"].diff().dt.days
    o = o.dropna(subset=["p_before"]).rename(columns={"p": "p_now"})
    o["cluster"] = o["platform"] + ":" + o["market_id"].astype(str)
    return o


def marketlens_pairs() -> pd.DataFrame:
    q = ml.at_life_fraction(0.25)[["market_id", "midpoint"]].rename(columns={"midpoint": "p_before"})
    h = ml.at_life_fraction(0.5)[["market_id", "midpoint", "y", "cluster"]].rename(columns={"midpoint": "p_now"})
    return h.merge(q, on="market_id")


KALSHI_BEFORE, KALSHI_NOW = 675, 450  # a quarter and half of a 15-minute window, fixed in the pre-registration


def kalshi_pairs(legacy: bool = True) -> pd.DataFrame:
    before = kc.snapshot(KALSHI_BEFORE, legacy=legacy)[["event_ticker", "mid"]].rename(columns={"mid": "p_before"})
    now = kc.snapshot(KALSHI_NOW, legacy=legacy)[["event_ticker", "mid", "y", "cluster"]].rename(columns={"mid": "p_now"})
    return now.merge(before, on="event_ticker")


def run(write: bool = True) -> dict:
    v: dict = {}
    f = forecastbench_pairs()
    v["fb_median_days"] = float(f["days"].median())
    analyse(f[f["platform"].isin(MARKETS)], "cluster", "fb_markets", v)
    for plat in ("polymarket", "manifold", "metaculus"):
        analyse(f[f["platform"] == plat], "cluster", f"fb_{plat}", v, seed=1)
    analyse(marketlens_pairs(), "cluster", "ml", v, seed=2)
    analyse(kalshi_pairs(legacy=True), "cluster", "kalshi_prereg", v, seed=3)
    analyse(kalshi_pairs(legacy=False), "cluster", "kalshi_current_label", v, seed=3)
    if write:
        results.write("momentum", v, "observed",
                      "Outcome on current price and last move, logistic; market or event bootstrap.")
        results.report("track13_momentum", render(v))
    return {"values": v}


def _f(x: float, d: int = 2) -> str:
    return f"{x:+.{d}f}".replace("-", "−")


def render(v: dict) -> str:
    L = [
        "# Track 13: momentum",
        "",
        "Generated by `seventypercent momentum`. Every figure is in `results/momentum.json`.",
        "",
        "c is the coefficient on the last move in log-odds, holding the current price fixed: above 0 means the move "
        "continues (underreaction), below 0 that it reverses. b is the calibration slope. The binned gap is the "
        "outcome rate minus the price for risers, minus the same for fallers, within tenths of the current price.",
        "",
        f"ForecastBench pairs are consecutive observations of one question, median {v['fb_median_days']:.0f} days "
        "apart. Marketlens pairs are the midpoint at a quarter and at half of each market's recorded life.",
        "",
        "| Sample | Pairs | Clusters | Rose / fell | Median move | b [95% CI] | c [95% CI] | Binned gap [95% CI] | Middle: pairs, gap [95% CI] |",
        "|---|---:|---:|---|---:|---|---|---|---|",
    ]
    for pre, label in (("fb_markets", "ForecastBench, Polymarket and Manifold"), ("fb_polymarket", "Polymarket"),
                       ("fb_manifold", "Manifold"), ("fb_metaculus", "Metaculus (not a market)"),
                       ("ml", "Marketlens Polymarket books"),
                       ("kalshi_prereg", "Kalshi 15-minute crypto, pre-registered"),
                       ("kalshi_current_label", "Kalshi 15-minute crypto, current label")):
        L.append(f"| {label} | {v[f'{pre}_n']:,} | {v[f'{pre}_clusters']:,} | {v[f'{pre}_rose']} / "
                 f"{v[f'{pre}_fell']} | {v[f'{pre}_median_abs_move']:.3f} | {v[f'{pre}_b']:.2f} "
                 f"[{v[f'{pre}_b_ci_low']:.2f}, {v[f'{pre}_b_ci_high']:.2f}] | {_f(v[f'{pre}_c'])} "
                 f"[{_f(v[f'{pre}_c_ci_low'])}, {_f(v[f'{pre}_c_ci_high'])}] | {_f(v[f'{pre}_gap'], 3)} "
                 f"[{_f(v[f'{pre}_gap_ci_low'], 3)}, {_f(v[f'{pre}_gap_ci_high'], 3)}] | {v[f'{pre}_mid_n']}, "
                 f"{_f(v[f'{pre}_mid_gap'], 3)} [{_f(v[f'{pre}_mid_gap_ci_low'], 3)}, "
                 f"{_f(v[f'{pre}_mid_gap_ci_high'], 3)}] |")
    L += [
        "",
        "The middle column is current prices from 30% to 70%. That cut was picked after seeing which tenths drove "
        "the binned gap on ForecastBench, so it is exploratory there. On Kalshi's crypto windows it is the "
        "pre-registered test (docs/preregistration-momentum-kalshi.md): the lead replicates only if that interval "
        "sits above zero.",
        "",
        "Scope: two snapshots per pair, not a continuous price path; moves within the gap are not seen. Prices "
        "are clipped at 1% and 99% on the log-odds scale.",
        "",
    ]
    return "\n".join(L)

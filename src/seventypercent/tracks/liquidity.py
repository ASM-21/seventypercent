"""Track 10. Are thin markets less accurate, and do they carry the longshot pattern?

Kalshi's own working paper (Kagan and Baiocchi, 2026) reports accuracy rising
with volume. That comparison mixes kinds of question: high-volume markets are
different questions from low-volume ones. This track holds the question fixed.

Kalshi. One kind of market only: will BTC, ETH, SOL or XRP finish a 15-minute
window above where it opened. About 5,600 labelable windows over fifteen days
(the collector's full release; versions before 0.6 used the three days committed
to its repository).
Each window is scored at its first two-sided book 10, 5 and 2 minutes before
close. Liquidity is the size resting in the top five levels of both sides at
that moment. Bitcoin's book is several times deeper than the others, so depth
terciles are taken both across all windows and within each asset; the
within-asset split is the cleaner one, since asset and depth move together.

Polymarket. Marketlens's books at half life (track 9's headline snapshot),
split by the size at the best bid and ask. These are many kinds of question,
so this is the weaker comparison.

Accuracy is measured three ways, because a raw Brier score mostly reflects how
far from 50% the prices are, not how good they are:

* excess Brier: the Brier score minus mean(p(1 - p)), the score calibrated
  prices would get on average. Positive means worse than calibrated.
* the calibration slope b (above 1: longshots overpriced).
* mean(y - p): whether the priced side wins more or less often than priced.

Intervals resample clusters: for Kalshi, the 15-minute slot (the four assets
move together); for Polymarket, the event.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results, stats
from ..sources import kalshi_crypto as kc
from ..sources import marketlens as ml

SNAPSHOTS = (600, 300, 120)
HEADLINE = 300
TERCILES = ("thin", "middle", "deep")
N_BOOT = 1000


def measures(p: np.ndarray, y: np.ndarray) -> dict:
    brier = float(np.mean((p - y) ** 2))
    expected = float(np.mean(p * (1 - p)))
    return {"n": int(len(p)), "brier": brier, "excess_brier": brier - expected,
            "b": stats.recalibration(p, y).b, "bias": float(np.mean(y - p))}


def tercile(x: pd.Series) -> pd.Series:
    return pd.qcut(x.rank(method="first"), 3, labels=list(TERCILES))


def compare(d: pd.DataFrame, group: str, seed: int = 0) -> tuple[dict, dict]:
    """Measures per group with cluster-bootstrap intervals, and thin minus deep differences."""
    p, y = d["p"].to_numpy(float), d["y"].to_numpy(float)
    g = d[group].astype(str).to_numpy()
    codes, uniq = pd.factorize(d["cluster"])
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    point = {lvl: measures(p[g == lvl], y[g == lvl]) for lvl in TERCILES}
    keys = ("excess_brier", "b", "bias")
    boots = {lvl: {k: [] for k in keys} for lvl in TERCILES}
    diffs = {k: [] for k in keys}
    for pick in stats.fast_index_bootstrap(len(uniq), N_BOOT, seed):
        idx = np.concatenate([members[j] for j in pick])
        pp, yy, gg = p[idx], y[idx], g[idx]
        m = {lvl: measures(pp[gg == lvl], yy[gg == lvl]) for lvl in TERCILES}
        for lvl in TERCILES:
            for k in keys:
                boots[lvl][k].append(m[lvl][k])
        for k in keys:
            diffs[k].append(m["thin"][k] - m["deep"][k])
    for lvl in TERCILES:
        for k in keys:
            point[lvl][f"{k}_ci"] = stats.ci(np.array(boots[lvl][k]))
    diff = {k: {"value": point["thin"][k] - point["deep"][k], "ci": stats.ci(np.array(diffs[k]))} for k in keys}
    return point, diff


def kalshi_frame(seconds: int) -> pd.DataFrame:
    s = kc.snapshot(seconds)
    s = s.assign(p=s["mid"])
    s["pooled"] = tercile(s["depth5"])
    s["within_asset"] = s.groupby("asset", group_keys=False)["depth5"].apply(tercile)
    return s


def polymarket_frame() -> pd.DataFrame:
    s = ml.at_life_fraction(0.5)
    s = s.assign(p=s["midpoint"], depth=s["bid_depth"] + s["ask_depth"])
    s = s[s["depth"].notna()]
    s["pooled"] = tercile(s["depth"])
    return s


def overall_slope(d: pd.DataFrame, seed: int = 0) -> tuple[float, float, float]:
    p, y = d["p"].to_numpy(float), d["y"].to_numpy(float)
    codes, uniq = pd.factorize(d["cluster"])
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    bs = [stats.recalibration(p[i], y[i]).b
          for i in (np.concatenate([members[j] for j in pick])
                    for pick in stats.fast_index_bootstrap(len(uniq), N_BOOT, seed))]
    lo, hi = stats.ci(np.array(bs))
    return stats.recalibration(p, y).b, lo, hi


def label_check() -> float:
    """Share of usable windows whose last two-sided mid before close agrees with the derived outcome."""
    b = kc.book()
    last = b[b["mid"].notna()].sort_values("slot_ts").groupby("event_ticker", as_index=False).tail(1)
    o = kc.outcomes()
    m = last.merge(o.loc[o["usable"], ["event_ticker", "y"]], on="event_ticker")
    return float(((m["mid"] > 0.5) == (m["y"] == 1)).mean())


def _store(v: dict, pre: str, point: dict, diff: dict) -> None:
    for lvl, m in point.items():
        for k in ("n", "brier", "excess_brier", "b", "bias"):
            v[f"{pre}_{lvl}_{k}"] = m[k]
        for k in ("excess_brier", "b", "bias"):
            v[f"{pre}_{lvl}_{k}_ci_low"], v[f"{pre}_{lvl}_{k}_ci_high"] = m[f"{k}_ci"]
    for k, x in diff.items():
        v[f"{pre}_thin_minus_deep_{k}"] = x["value"]
        v[f"{pre}_thin_minus_deep_{k}_ci_low"], v[f"{pre}_thin_minus_deep_{k}_ci_high"] = x["ci"]


def run(write: bool = True) -> dict:
    v, tables = {}, {}
    o = kc.outcomes()
    v["kalshi_windows"] = int(len(o))
    v["kalshi_windows_usable"] = int(o["usable"].sum())
    v["kalshi_dropped_near_strike"] = int((o["margin_bp"].abs() < kc.MIN_MARGIN_BP).sum())
    v["kalshi_label_next_strike"] = int((o["label"] == "next_strike").sum())
    v["kalshi_label_ties"] = int((o["label"] == "tie").sum())
    both = o[o["legacy_usable"] & (o["label"] == "next_strike")]
    v["kalshi_label_agrees_with_last_reading"] = float(((both["margin_bp"] > 0).astype(int) == both["y"]).mean())
    v["kalshi_label_agrees_with_final_mid"] = label_check()
    for sec in SNAPSHOTS:
        s = kalshi_frame(sec)
        pre = f"kalshi_{sec}s"
        v[f"{pre}_n"] = int(len(s))
        v[f"{pre}_slots"] = int(s["cluster"].nunique())
        v[f"{pre}_overall_b"], v[f"{pre}_overall_b_ci_low"], v[f"{pre}_overall_b_ci_high"] = overall_slope(s)
        legacy = kc.snapshot(sec, legacy=True).assign(p=lambda x: x["mid"])
        v[f"{pre}_legacy_n"] = int(len(legacy))
        v[f"{pre}_legacy_b"], v[f"{pre}_legacy_b_ci_low"], v[f"{pre}_legacy_b_ci_high"] = overall_slope(legacy)
        e = measures(s["p"].to_numpy(float), s["y"].to_numpy(float))
        v[f"{pre}_overall_excess_brier"] = e["excess_brier"]
        for asset, g in s.groupby("asset"):
            v[f"{pre}_{asset}_median_depth5"] = float(g["depth5"].median())
            v[f"{pre}_{asset}_n"] = int(len(g))
        for split in ("pooled", "within_asset"):
            point, diff = compare(s, split)
            _store(v, f"{pre}_{split}", point, diff)
            tables[(f"Kalshi, {sec // 60} minutes before close", split)] = (point, diff)
    pm = polymarket_frame()
    v["polymarket_half_life_n"] = int(len(pm))
    point, diff = compare(pm, "pooled")
    _store(v, "polymarket_half_life_pooled", point, diff)
    tables[("Polymarket, half life", "pooled")] = (point, diff)
    lows = [x for k, x in v.items() if k.endswith("thin_minus_deep_excess_brier_ci_low")]
    highs = [v[k.replace("_ci_low", "_ci_high")] for k in v if k.endswith("thin_minus_deep_excess_brier_ci_low")]
    v["comparisons"] = len(lows)
    v["comparisons_excluding_zero"] = int(sum((lo > 0) or (hi < 0) for lo, hi in zip(lows, highs)))
    if write:
        results.write("liquidity", v, "observed",
                      "Accuracy by order-book depth tercile at fixed times before close; slot or event bootstrap.")
        results.report("track10_liquidity", render(v, tables))
    return {"values": v, "tables": tables}


def _f(x: float, d: int = 3) -> str:
    return f"{x:+.{d}f}".replace("-", "−")


def render(v: dict, tables: dict) -> str:
    h = f"kalshi_{HEADLINE}s"
    L = [
        "# Track 10: liquidity and accuracy",
        "",
        "Generated by `seventypercent liquidity`. Every figure is in `results/liquidity.json`.",
        "",
        f"Kalshi: {v['kalshi_windows']:,} 15-minute crypto windows over 15 days, of which "
        f"{v['kalshi_windows_usable']:,} have a usable outcome. {v['kalshi_label_next_strike']:,} are labelled from "
        "the next window's strike, which is the settlement average at the moment this window closed; "
        f"{v['kalshi_label_ties']} tie their own strike to the cent and are dropped. Where the last reading of the "
        "average finished at least 1 basis point from the strike, the two labels agree in "
        f"{v['kalshi_label_agrees_with_last_reading']:.1%} of windows, and the label agrees with the side of 50% the "
        f"last book sat on in {v['kalshi_label_agrees_with_final_mid']:.1%}. Depth is the size in the top five levels "
        "of both sides.",
        "",
        "| Minutes before close | Windows | Slope b [95% CI], all windows | Excess Brier | Old rule: windows, b [95% CI] |",
        "|---:|---:|---|---:|---|",
        *[f"| {sec // 60} | {v[f'kalshi_{sec}s_n']:,} | {v[f'kalshi_{sec}s_overall_b']:.2f} "
          f"[{v[f'kalshi_{sec}s_overall_b_ci_low']:.2f}, {v[f'kalshi_{sec}s_overall_b_ci_high']:.2f}] | "
          f"{_f(v[f'kalshi_{sec}s_overall_excess_brier'])} | {v[f'kalshi_{sec}s_legacy_n']:,}, "
          f"{v[f'kalshi_{sec}s_legacy_b']:.2f} [{v[f'kalshi_{sec}s_legacy_b_ci_low']:.2f}, "
          f"{v[f'kalshi_{sec}s_legacy_b_ci_high']:.2f}] |" for sec in SNAPSHOTS],
        "",
        "The old rule (versions before 0.6) dropped windows that finished within 1 basis point of the strike. That "
        "is a selection on the outcome: it removes coin flips from markets priced far from 50%, so the remaining "
        "outcomes look more extreme than their prices and the slope rises. The last column shows by how much.",
        "",
        "| Asset | Windows | Median depth, 5 minutes out |",
        "|---|---:|---:|",
    ]
    for a in ("BTC", "ETH", "SOL", "XRP"):
        if f"{h}_{a}_n" in v:
            L.append(f"| {a} | {v[f'{h}_{a}_n']:,} | {v[f'{h}_{a}_median_depth5']:,.0f} |")
    L += [
        "",
        "Excess Brier is the Brier score minus what calibrated prices would score on the same prices; positive is "
        "worse. b above 1 means longshots overpriced. Bias is mean(outcome minus price).",
        "",
    ]
    for (title, split), (point, diff) in tables.items():
        L += [f"## {title}, depth terciles {'within each asset' if split == 'within_asset' else 'across all'}", "",
              "| Depth | n | Brier | Excess Brier [95% CI] | b [95% CI] | Bias [95% CI] |",
              "|---|---:|---:|---|---|---|"]
        for lvl in TERCILES:
            m = point[lvl]
            L.append(f"| {lvl} | {m['n']:,} | {m['brier']:.3f} | {_f(m['excess_brier'])} "
                     f"[{_f(m['excess_brier_ci'][0])}, {_f(m['excess_brier_ci'][1])}] | {m['b']:.2f} "
                     f"[{m['b_ci'][0]:.2f}, {m['b_ci'][1]:.2f}] | {_f(m['bias'])} [{_f(m['bias_ci'][0])}, "
                     f"{_f(m['bias_ci'][1])}] |")
        L += ["", f"Thin minus deep: excess Brier {_f(diff['excess_brier']['value'])} "
              f"[{_f(diff['excess_brier']['ci'][0])}, {_f(diff['excess_brier']['ci'][1])}], b "
              f"{_f(diff['b']['value'], 2)} [{_f(diff['b']['ci'][0], 2)}, {_f(diff['b']['ci'][1], 2)}].", ""]
    L += [
        "Scope: Kalshi's crypto windows are one product over fifteen days, labelled from the settlement index "
        "rather than Kalshi's own settlement record. Depth is measured at the snapshot, not averaged over the window.",
        "",
    ]
    return "\n".join(L)

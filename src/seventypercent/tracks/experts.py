"""Track 5. Do superforecasters beat the market on the same questions?

ForecastBench's July 2024 round asked superforecasters to forecast questions
drawn from Polymarket, Manifold, Metaculus and INFER. Each question showed the
market's value at the freeze date (July 12, 2024); forecasts were due July 21.
This track scores the superforecaster median against that market value on the
questions that have since resolved.

The comparison is not simultaneous. Superforecasters could see up to nine days
of news the frozen price could not. Biden's withdrawal from the 2024 race on
July 21 falls inside that window. The track therefore reports the raw gap and
then removes questions whose answer was plausibly settled inside the window,
by a rule: the superforecaster median is within half a percentage point of
certainty while the frozen price was between 5% and 95%. The rule was chosen
after seeing the data, so the report sweeps the threshold from 1% down to exact
certainty. It is conservative: a question like Harris's nomination (frozen at
52%, superforecasters at 97%) moved on the same news and is not removed, so the
cleaned gap is still an upper bound on the superforecasters' edge.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results, stats
from ..sources import forecastbench as fb

FREEZE, DUE = pd.Timestamp("2024-07-12"), pd.Timestamp("2024-07-21")
HUMAN_SET = "2024-07-21-human.json"
N_BOOT = 5000
THRESH = 0.005
SWEEP = (0.01, 0.005, 0.001, 0.0)


def sample() -> pd.DataFrame:
    q = fb.questions()
    q = q[q["question_set"] == HUMAN_SET][["platform", "market_id", "question", "value"]]
    sf = fb.superforecasters()
    agg = sf.groupby(["platform", "market_id"]).agg(p_sup=("forecast", "median"), n_sup=("forecast", "size"),
                                                    ).reset_index()
    out, _ = fb.resolutions()
    m = q.merge(agg, on=["platform", "market_id"]).merge(out, on=["platform", "market_id"])
    m = m[m["y"].isin([0, 1])].rename(columns={"value": "p_mkt"})
    m["y"] = m["y"].astype(int)
    m["settled_in_window"] = flag(m, THRESH)
    return m.reset_index(drop=True)


def flag(m: pd.DataFrame, thresh: float) -> pd.Series:
    return ((m["p_sup"] <= thresh) | (m["p_sup"] >= 1 - thresh)) & m["p_mkt"].between(0.05, 0.95)


def compare(m: pd.DataFrame, n_boot: int = N_BOOT, seed: int = 0) -> dict:
    y = m["y"].to_numpy()
    bm = (m["p_mkt"].to_numpy() - y) ** 2
    bs = (m["p_sup"].to_numpy() - y) ** 2
    ba = ((m["p_mkt"].to_numpy() + m["p_sup"].to_numpy()) / 2 - y) ** 2
    d = bs - bm
    rng = np.random.default_rng(seed)
    boot = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(n_boot)])
    return {"n": int(len(m)), "brier_market": float(bm.mean()), "brier_super": float(bs.mean()),
            "brier_average": float(ba.mean()), "diff": float(d.mean()), "diff_ci": stats.ci(boot),
            "share_super_closer": float((bs < bm).mean()), "share_tied": float((bs == bm).mean()),
            "top3_share_of_gap": float(np.sort(d)[:3].sum() / d.sum()) if d.sum() < 0 else float("nan")}


def run(write: bool = True) -> dict:
    m = sample()
    full = compare(m)
    clean = compare(m[~m["settled_in_window"]])
    plats = {p: compare(g) for p, g in m.groupby("platform")}
    flagged = m[m["settled_in_window"]].sort_values("p_mkt")
    values = {f"all_{k}": v for k, v in full.items() if k != "diff_ci"}
    values["all_diff_ci_low"], values["all_diff_ci_high"] = full["diff_ci"]
    values.update({f"clean_{k}": v for k, v in clean.items() if k != "diff_ci"})
    values["clean_diff_ci_low"], values["clean_diff_ci_high"] = clean["diff_ci"]
    values["n_flagged"] = int(m["settled_in_window"].sum())
    sweep = []
    for th in SWEEP:
        c = compare(m[~flag(m, th)])
        sweep.append({"thresh": th, "n_removed": int(flag(m, th).sum()), **c})
        values[f"sweep_{th}_diff"] = c["diff"]
        values[f"sweep_{th}_ci_high"] = c["diff_ci"][1]
    values["sweep_all_ci_include_zero"] = all(r["diff_ci"][0] <= 0 <= r["diff_ci"][1] for r in sweep)
    values["median_supers_per_question"] = float(m["n_sup"].median())
    for p, c in plats.items():
        values[f"{p}_n"] = c["n"]
        values[f"{p}_diff"] = c["diff"]
    values["gap_share_from_flagged"] = float(
        ((m.loc[m["settled_in_window"], "p_sup"] - m.loc[m["settled_in_window"], "y"]) ** 2
         - (m.loc[m["settled_in_window"], "p_mkt"] - m.loc[m["settled_in_window"], "y"]) ** 2).sum()
        / ((m["p_sup"] - m["y"]) ** 2 - (m["p_mkt"] - m["y"]) ** 2).sum()
    )
    if write:
        results.write("experts", values, "observed",
                      "Superforecaster median vs frozen market value, ForecastBench 2024-07-21 round; question bootstrap.")
        results.report("track5_experts", render(full, clean, plats, flagged, values, sweep))
    return {"values": values, "sample": m}


def render(full, clean, plats, flagged, v, sweep) -> str:
    L = [
        "# Track 5: superforecasters vs the market",
        "",
        "Generated by `seventypercent experts`. Every figure is in `results/experts.json`.",
        "",
        f"{full['n']} resolved market questions from ForecastBench's July 2024 round, a median of "
        f"{v['median_supers_per_question']:.0f} superforecasters each. Market price frozen {FREEZE.date()}; "
        f"forecasts due {DUE.date()}.",
        "",
        "| Sample | Questions | Brier market | Brier superforecasters | Brier of the average | Super minus market [95% CI] | Supers closer |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for name, c in (("All resolved", full), ("Without questions settled in the window", clean)):
        L.append(f"| {name} | {c['n']} | {c['brier_market']:.3f} | {c['brier_super']:.3f} | {c['brier_average']:.3f} | "
                 f"{c['diff']:+.3f} [{c['diff_ci'][0]:+.3f}, {c['diff_ci'][1]:+.3f}] | {c['share_super_closer']:.0%} |")
    L += ["", "## Threshold sweep", "", "| Removed if super median within | Removed | Super minus market [95% CI] |",
          "|---:|---:|---|"]
    for r in sweep:
        L.append(f"| {r['thresh']:.3f} | {r['n_removed']} | {r['diff']:+.3f} [{r['diff_ci'][0]:+.3f}, {r['diff_ci'][1]:+.3f}] |")
    L += ["", "## By platform (all resolved)", "", "| Platform | Questions | Super minus market |", "|---|---:|---:|"]
    for p, c in plats.items():
        L.append(f"| {p} | {c['n']} | {c['diff']:+.3f} |")
    L += [
        "",
        f"## The {v['n_flagged']} questions flagged as settled inside the window",
        "",
        f"Rule: superforecaster median within {THRESH:.1%} of 0 or 1, while the frozen market price was "
        f"between 5% and 95%. These {v['n_flagged']} questions account for {v['gap_share_from_flagged']:.0%} of the "
        "superforecasters' total Brier advantage.",
        "",
        "| Platform | Question | Frozen price | Super median | Outcome |",
        "|---|---|---:|---:|---:|",
    ]
    for _, r in flagged.iterrows():
        L.append(f"| {r['platform']} | {r['question'][:80]} | {r['p_mkt']:.3f} | {r['p_sup']:.3f} | {r['y']} |")
    L.append("")
    return "\n".join(L)

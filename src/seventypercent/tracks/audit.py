"""Track 7. Do the public datasets behave like what they claim to be?

Before trusting a price column, check it. Each check here is a property any
correct dataset must have, so a failure is evidence of a defect, not a finding
about markets.

1. ForecastBench: a market's recorded outcome never changes between resolution
   sets; how many dated values fall on or after the resolution date (and are
   dropped); what share of each platform's sampled markets has resolved, which
   bounds the selection problem the falsification track attacks.
2. Anthral: whether the lifetime average price (TWAP) separates markets that
   resolved YES from those that resolved NO (AUC, 0.5 = no information), by
   platform and by single- vs multi-outcome event; and the range the column is
   restricted to.
3. Pairs: one outcome per pair.
4. Midterms: the two sides of each quote sum to about 100 cents.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results
from ..sources import anthral, midterms, pairs
from ..sources import forecastbench as fb


def auc(score: np.ndarray, y: np.ndarray) -> float:
    """Probability a random YES market has a higher score than a random NO market (ties count half)."""
    score, y = np.asarray(score, float), np.asarray(y, int)
    pos, neg = score[y == 1], score[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def forecastbench_checks() -> dict:
    q = fb.questions()
    out, horizon = fb.resolutions()
    keys = q[["platform", "market_id"]].drop_duplicates()
    merged = keys.merge(out, on=["platform", "market_id"], how="left")
    v = {"fb_conflicting_outcomes": fb.check_outcomes_consistent(),
         "fb_markets_sampled": int(len(keys)), "fb_markets_resolved": int(merged["y"].notna().sum())}
    for plat, g in merged.groupby("platform"):
        v[f"fb_{plat}_sampled"] = int(len(g))
        v[f"fb_{plat}_resolved_share"] = float(g["y"].notna().mean())
    allobs = pd.concat([q.rename(columns={"freeze": "t"})[["platform", "market_id", "t", "value"]],
                        horizon], ignore_index=True).drop_duplicates()
    a = allobs.merge(out, on=["platform", "market_id"])
    v["fb_values_on_or_after_resolution"] = int((a["t"] >= a["t_resolved"]).sum())
    v["fb_values_before_resolution"] = int((a["t"] < a["t_resolved"]).sum())
    v["fb_last_resolution_set"] = str(max(p.rsplit("/", 1)[-1][:10] for p in fb._files("resolution_sets")))
    # ForecastBench's resolution_date for a resolved market is not always the
    # day the event happened: some fall after the last date in the data.
    data_end = q["freeze"].max()
    v["fb_data_end"] = str(data_end.date())
    v["fb_resolution_date_after_data_end"] = int((out["t_resolved"] > data_end).sum())
    return v


def anthral_checks() -> tuple[dict, list[dict]]:
    d = anthral.raw()
    m = d[d["twap_source"] == "market"]
    rows = []
    for (src, multi), g in m.groupby([m["source"], m["event_size"] > 1]):
        rows.append({"source": src, "events": "multi-outcome" if multi else "single", "n": int(len(g)),
                     "auc": auc(g["twap"].to_numpy(), g["y"].to_numpy()),
                     "mean_twap_yes": float(g.loc[g["y"] == 1, "twap"].mean()),
                     "mean_twap_no": float(g.loc[g["y"] == 0, "twap"].mean())})
    v = {"anthral_n": int(len(d)), "anthral_n_market_twap": int(len(m)),
         "anthral_twap_min": float(m["twap"].min()), "anthral_twap_max": float(m["twap"].max()),
         "anthral_imputed": int((d["twap_source"] != "market").sum())}
    for r in rows:
        k = f"anthral_{r['source']}_{'multi' if r['events'] == 'multi-outcome' else 'single'}"
        v[f"{k}_n"] = r["n"]
        v[f"{k}_auc"] = r["auc"]
    # Sports three-way events (home win, draw, away win) are mutually exclusive
    # and exhaustive, so their prices must sum to about one.
    sp = m[(m["lossfunk_category"] == "SPORTS") & (m["event_size"] == 3) & (m["event_yes_count"] == 1)]
    sums = sp.groupby(["source", "event_id"])["twap"].agg(["sum", "size"])
    sums = sums[sums["size"] == 3].reset_index()
    for src, g in sums.groupby("source"):
        v[f"anthral_{src}_3way_events"] = int(len(g))
        v[f"anthral_{src}_3way_median_sum"] = float(g["sum"].median())
    return v, rows


def other_checks() -> dict:
    h = pairs.hourly()
    r = midterms.races()
    raw = r["democratic_price_pct"] + r["republican_price_pct"]
    return {"pairs_with_two_outcomes": int((h.groupby("pair_id")["outcome"].nunique() > 1).sum()),
            "midterms_quotes_off_by_more_than_5c": int(((raw - 100).abs() > 5).sum()),
            "midterms_quote_sum_min": float(raw.min())}


def run(write: bool = True) -> dict:
    v = forecastbench_checks()
    a, rows = anthral_checks()
    v.update(a)
    v.update(other_checks())
    if write:
        results.write("audit", v, "observed", "Integrity checks on every source.")
        results.report("track7_audit", render(v, rows))
    return {"values": v, "anthral": rows}


def render(v: dict, rows: list[dict]) -> str:
    L = [
        "# Track 7: data audit",
        "",
        "Generated by `seventypercent audit`. Every figure is in `results/audit.json`.",
        "",
        "## ForecastBench",
        "",
        f"- Markets whose outcome differs between resolution sets: {v['fb_conflicting_outcomes']}.",
        f"- Dated values on or after the market's resolution date, dropped: {v['fb_values_on_or_after_resolution']:,} "
        f"(kept: {v['fb_values_before_resolution']:,}).",
        f"- Resolved markets whose recorded resolution date falls after the last date in the data "
        f"({v['fb_data_end']}): {v['fb_resolution_date_after_data_end']}. For those the field is a scheduled date, "
        "not the day the event happened, so days-to-resolution (track 3's bins) is approximate. Every scored "
        "price is still from before the outcome was known: freeze values come from open markets and horizon "
        "values from rows marked unresolved.",
        f"- Markets sampled into a question set: {v['fb_markets_sampled']:,}; resolved by the last resolution set "
        f"({v['fb_last_resolution_set']}): {v['fb_markets_resolved']:,}.",
        "",
        "| Platform | Markets sampled | Share resolved |",
        "|---|---:|---:|",
    ]
    for plat in ("polymarket", "manifold", "metaculus", "infer"):
        L.append(f"| {plat} | {v[f'fb_{plat}_sampled']:,} | {v[f'fb_{plat}_resolved_share']:.1%} |")
    L += [
        "",
        "Every calibration result here is on resolved markets only. Unresolved markets are mostly long-dated, so the "
        "falsification track re-runs the headline on markets that were due to close well before the data ends.",
        "",
        "## Anthral lifetime average prices",
        "",
        f"The TWAP column covers {v['anthral_n_market_twap']:,} of {v['anthral_n']:,} markets (the rest are imputed and "
        f"excluded) and runs from {v['anthral_twap_min']:.2f} to {v['anthral_twap_max']:.2f}, so it says nothing "
        "about prices below 10% or above 90%.",
        "",
        "AUC is the chance that a market which resolved YES had a higher TWAP than one that resolved NO. 0.5 means "
        "the column carries no information about the outcome.",
        "",
        "| Source | Events | Markets | AUC | Mean TWAP, resolved YES | Mean TWAP, resolved NO |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        L.append(f"| {r['source']} | {r['events']} | {r['n']:,} | {r['auc']:.3f} | {r['mean_twap_yes']:.3f} | "
                 f"{r['mean_twap_no']:.3f} |")
    L += [""]
    for src in ("kalshi", "polymarket"):
        if f"anthral_{src}_3way_events" in v:
            L.append(f"- {src}: {v[f'anthral_{src}_3way_events']} three-way sports events (win, draw, loss; exactly "
                     f"one resolved YES). Median sum of the three TWAPs: {v[f'anthral_{src}_3way_median_sum']:.2f} "
                     "(a coherent price set sums to about 1).")
    L += [
        "",
        "Kalshi's and Metaculus's TWAPs pass. Polymarket's do not: in multi-outcome events the column ranks "
        "losers above winners, and mutually exclusive outcomes sum far above one. That looks like a defect in "
        "how the column was built for Polymarket (for example the wrong outcome token), not a property of "
        "Polymarket. Polymarket TWAPs are excluded everywhere in this repository.",
        "",
        "## Pairs and midterms",
        "",
        f"- Pairs with more than one recorded outcome: {v['pairs_with_two_outcomes']}.",
        f"- Midterm races whose two quotes sum to more than 5 cents away from 100: "
        f"{v['midterms_quotes_off_by_more_than_5c']} (lowest sum {v['midterms_quote_sum_min']:.1f} cents).",
        "",
    ]
    return "\n".join(L)

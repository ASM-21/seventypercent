"""Track 9. Does the longshot pattern survive fees and the bid-ask spread?

Track 2's returns assume a trader pays exactly the quoted probability and no
fee. Real traders cross a spread and, on most venues, pay a taker fee. This
track asks whether the mispricing is larger than those costs.

Fees. Both large regulated venues charge takers in proportion to p(1 - p):

* Polymarket: ``fee = contracts x rate x p x (1 - p)``; makers pay nothing. The
  rate has varied by category and over time (0 for geopolitics, 0.01 to 0.07
  elsewhere), so it is swept rather than assumed.
* Kalshi: ``0.07 x contracts x p x (1 - p)`` for takers, rounded up. With
  fractional fee accounting the rounding is negligible for any real order,
  so it is ignored here.

Per dollar staked at price p that is ``rate x (1 - p)``: about 7% of the stake
on a 5-cent longshot at Kalshi's rate, under 0.5% on a 95-cent favourite.

Part A re-prices track 2's Polymarket bets (first observed price, one row per
market) at each fee rate and finds the half-spread at which each would break
even. ForecastBench records a single price, not a book, so Part A cannot see
the spread itself.

Part B uses Marketlens's Polymarket books, which do record the best bid and
ask, for 2,278 markets in 7 events (June to September 2026). Each market is
oriented so its cheaper side is the "longshot" and scored at a fixed point in
its recorded life. Buying the longshot costs its ask; backing the favourite
(fading the longshot) costs one minus the longshot's bid. Intervals resample
whole events (a game with all its side markets, a fight, or an hour of Bitcoin
markets), since markets on the same game or hour share one outcome path.

What this cannot see: queue position and fills for resting (maker) orders,
which pay no fee and no spread but trade mostly against better-informed flow;
depth beyond the best level; and capital locked until resolution.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .. import results, stats
from ..schema import validate
from ..sources import forecastbench as fb
from ..sources import marketlens as ml
from .audit import auc

RATES = {"none": 0.0, "0.01": 0.01, "0.04": 0.04, "0.05": 0.05, "kalshi_0.07": 0.07}
LONGSHOT, FAVOURITE = 0.15, 0.85
FRACTIONS = {"first_book": 0.0, "quarter_life": 0.25, "half_life": 0.5}
HEADLINE = "half_life"
BUCKETS = (0.0, 0.05, 0.10, 0.15, 0.25, 0.35, 0.50)
N_BOOT = 2000


def fee(q, rate: float):
    """Taker fee per contract bought at price q."""
    q = np.asarray(q, float)
    return rate * q * (1 - q)


def per_dollar(payoff, q, rate: float) -> np.ndarray:
    """Return per dollar of an equal-dollar bet that pays ``payoff`` per contract bought at ``q`` plus fee."""
    q = np.asarray(q, float)
    return np.asarray(payoff, float) / (q + fee(q, rate)) - 1


def cluster_mean_ci(r: np.ndarray, cluster: np.ndarray, n_boot: int = N_BOOT, seed: int = 0) -> tuple[float, float]:
    codes, uniq = pd.factorize(cluster)
    sums = np.bincount(codes, weights=r, minlength=len(uniq))
    counts = np.bincount(codes, minlength=len(uniq)).astype(float)
    draws = stats.fast_index_bootstrap(len(uniq), n_boot, seed)
    return stats.ci(sums[draws].sum(1) / counts[draws].sum(1))


def break_even_half_spread(payoff, p, rate: float) -> float:
    """Half-spread h (added to every price paid) at which the bets' mean return is zero."""
    payoff, p = np.asarray(payoff, float), np.asarray(p, float)

    def f(h):
        return per_dollar(payoff, np.clip(p + h, 0, 0.999), rate).mean()

    if f(0.0) <= 0:
        return 0.0
    return float(brentq(f, 0.0, 0.5))


# Part A: track 2's bets on ForecastBench Polymarket prices.

def forecastbench_part() -> dict:
    first = fb.first_observation(validate(fb.observations()))
    d = first[first["platform"] == "polymarket"].copy()
    d["cluster"] = d["market_id"]
    v = {}
    bets = {
        # Track 2's longshot set (YES under 15%), bought the other way: NO at 1 - p.
        "fade_longshot": (d[d["p"] < LONGSHOT], lambda s: 1 - s["y"], lambda s: 1 - s["p"]),
        "back_longshot": (d[(d["p"] < LONGSHOT) & (d["p"] > 0)], lambda s: s["y"], lambda s: s["p"]),
        "back_favourite": (d[d["p"] > FAVOURITE], lambda s: s["y"], lambda s: s["p"]),
    }
    for name, (s, payoff, price) in bets.items():
        pay, q = payoff(s).to_numpy(), price(s).to_numpy()
        v[f"fb_{name}_n"] = int(len(s))
        v[f"fb_{name}_price"] = float(q.mean())
        v[f"fb_{name}_win_rate"] = float(pay.mean())
        for key, rate in RATES.items():
            r = per_dollar(pay, q, rate)
            v[f"fb_{name}_return_{key}"] = float(r.mean())
            lo, hi = cluster_mean_ci(r, s["cluster"].to_numpy())
            v[f"fb_{name}_return_{key}_ci_low"], v[f"fb_{name}_return_{key}_ci_high"] = lo, hi
            v[f"fb_{name}_break_even_half_spread_{key}"] = break_even_half_spread(pay, q, rate)
    return v


# Part B: Marketlens Polymarket books with bid and ask.

def orient(s: pd.DataFrame) -> pd.DataFrame:
    """Re-express each book from its cheaper side: long_mid < 0.5."""
    flip = s["midpoint"] > 0.5
    o = pd.DataFrame({
        "market_id": s["market_id"], "cluster": s["cluster"], "folder": s["folder"],
        "mid": np.where(flip, 1 - s["midpoint"], s["midpoint"]),
        "bid": np.where(flip, 1 - s["best_ask"], s["best_bid"]),
        "ask": np.where(flip, 1 - s["best_bid"], s["best_ask"]),
        "y": np.where(flip, 1 - s["y"], s["y"]),
        "spread": s["spread"], "y_first": s["y"], "mid_first": s["midpoint"],
    })
    return o.reset_index(drop=True)


def slope(o: pd.DataFrame, seed: int = 0) -> tuple[float, float, float]:
    """Calibration slope on the first outcome's mid (orientation-free), event bootstrap."""
    p, y = o["mid_first"].to_numpy(), o["y_first"].to_numpy()
    b = stats.recalibration(p, y).b
    codes, uniq = pd.factorize(o["cluster"])
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    bs = np.empty(N_BOOT)
    for i, pick in enumerate(stats.fast_index_bootstrap(len(uniq), N_BOOT, seed)):
        idx = np.concatenate([members[j] for j in pick])
        bs[i] = stats.recalibration(p[idx], y[idx]).b
    lo, hi = stats.ci(bs)
    return b, lo, hi


def marketlens_part() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    v, strat_rows, bucket_rows = {}, [], []
    m = ml.markets()
    v["ml_markets"] = int(len(m))
    v["ml_events"] = int(m["cluster"].nunique())
    v["ml_folders"] = int(m["folder"].nunique())
    for fname, frac in FRACTIONS.items():
        o = orient(ml.at_life_fraction(frac))
        pre = f"ml_{fname}"
        v[f"{pre}_n"] = int(len(o))
        v[f"{pre}_events"] = int(o["cluster"].nunique())
        v[f"{pre}_auc"] = auc(o["mid_first"].to_numpy(), o["y_first"].to_numpy())
        v[f"{pre}_median_spread"] = float(o["spread"].median())
        v[f"{pre}_b"], v[f"{pre}_b_ci_low"], v[f"{pre}_b_ci_high"] = slope(o)
        tight = o[o["spread"] <= 0.10]
        v[f"{pre}_tight_n"] = int(len(tight))
        v[f"{pre}_tight_b"], v[f"{pre}_tight_b_ci_low"], v[f"{pre}_tight_b_ci_high"] = slope(tight)
        ls = o[o["mid"] < LONGSHOT]
        v[f"{pre}_longshot_n"] = int(len(ls))
        v[f"{pre}_longshot_events"] = int(ls["cluster"].nunique())
        v[f"{pre}_longshot_mid"] = float(ls["mid"].mean())
        v[f"{pre}_longshot_bid"] = float(ls["bid"].mean())
        v[f"{pre}_longshot_ask"] = float(ls["ask"].mean())
        v[f"{pre}_longshot_win_rate"] = float(ls["y"].mean())
        v[f"{pre}_longshot_median_spread"] = float(ls["spread"].median())
        v[f"{pre}_longshot_bid_at_most_1c"] = float((ls["bid"] <= 0.01).mean())
        # Near-decided markets sit on the price floor (bid 0.1c to 1c whatever the true chance), so the
        # favourite bet is also scored without longshots under 2 cents.
        ls2 = ls[ls["mid"] >= 0.02]
        bets = {
            "back_longshot": (ls, ls["y"], ls["ask"], ls["mid"]),
            "back_favourite": (ls, 1 - ls["y"], 1 - ls["bid"], 1 - ls["mid"]),
            "back_favourite_longshot_2c_up": (ls2, 1 - ls2["y"], 1 - ls2["bid"], 1 - ls2["mid"]),
        }
        for name, (src, pay, q_exec, q_mid) in bets.items():
            pay, q_exec, q_mid = pay.to_numpy(float), q_exec.to_numpy(float), q_mid.to_numpy(float)
            cl = src["cluster"].to_numpy()
            for price_name, q in (("mid", q_mid), ("executable", q_exec)):
                for key, rate in RATES.items():
                    if price_name == "mid" and key != "none":
                        continue
                    r = per_dollar(pay, q, rate)
                    lo, hi = cluster_mean_ci(r, cl)
                    k = f"{pre}_{name}_{price_name}_{key}"
                    v[k], v[f"{k}_ci_low"], v[f"{k}_ci_high"] = float(r.mean()), lo, hi
                    strat_rows.append({"snapshot": fname, "bet": name, "price": price_name, "fee_rate": key,
                                       "n": len(r), "return": float(r.mean()), "lo": lo, "hi": hi})
        if fname == HEADLINE:
            cut = pd.cut(o["mid"], BUCKETS, right=False)
            for iv, g in o.groupby(cut, observed=True):
                bucket_rows.append({"bucket": f"{iv.left:.2f} to {iv.right:.2f}", "n": len(g),
                                    "events": g["cluster"].nunique(), "bid": g["bid"].mean(),
                                    "mid": g["mid"].mean(), "ask": g["ask"].mean(), "win_rate": g["y"].mean()})
            for f, g in o.groupby("folder"):
                v[f"{pre}_{f}_n"] = int(len(g))
                v[f"{pre}_{f}_median_spread"] = float(g["spread"].median())
    return v, pd.DataFrame(strat_rows), pd.DataFrame(bucket_rows)


def run(write: bool = True) -> dict:
    v = forecastbench_part()
    mv, strat, buckets = marketlens_part()
    v.update(mv)
    if write:
        results.write("fees", v, "observed",
                      "Track 2's bets re-priced with taker fees (rate swept) and, on Marketlens books, at the real "
                      "bid and ask; event bootstrap.")
        results.report("track9_fees", render(v, strat, buckets))
    return {"values": v, "strategies": strat, "buckets": buckets}


def _pct(x: float) -> str:
    return f"{x * 100:+.1f}%".replace("-", "−")


def render(v: dict, strat: pd.DataFrame, buckets: pd.DataFrame) -> str:
    L = [
        "# Track 9: fees and spreads",
        "",
        "Generated by `seventypercent fees`. Every figure is in `results/fees.json`.",
        "",
        "Returns are per dollar, equal stake per bet, with a 95% interval. Fee rates are Polymarket-style taker "
        "rates (fee = rate x p x (1 - p) per contract); 0.07 is also Kalshi's taker rate. Which rate applied to a "
        "given market is not recorded, so every rate is shown.",
        "",
        "## Part A: track 2's Polymarket bets, re-priced",
        "",
        f"ForecastBench, first observed price, one row per market. The fade bet buys NO on the "
        f"{v['fb_fade_longshot_n']} markets priced under 15%, at an average of {v['fb_fade_longshot_price']:.3f}; "
        f"NO won {v['fb_fade_longshot_win_rate']:.1%} of the time.",
        "",
        "| Bet | Markets | No fee | 0.01 | 0.04 | 0.05 | 0.07 | Break-even half-spread, no fee |",
        "|---|---:|---|---|---|---|---|---:|",
    ]
    for name in ("fade_longshot", "back_longshot", "back_favourite"):
        cells = [f"{_pct(v[f'fb_{name}_return_{k}'])} [{_pct(v[f'fb_{name}_return_{k}_ci_low'])}, "
                 f"{_pct(v[f'fb_{name}_return_{k}_ci_high'])}]" for k in RATES]
        L.append(f"| {name.replace('_', ' ')} | {v[f'fb_{name}_n']} | " + " | ".join(cells)
                 + f" | {v[f'fb_{name}_break_even_half_spread_none'] * 100:.2f} cents |")
    L += [
        "",
        "The break-even half-spread is the amount added to every price paid at which the bet's average return "
        "reaches zero. ForecastBench records no book, so Part A cannot say whether real spreads were wider.",
        "",
        "## Part B: Marketlens order books",
        "",
        f"{v['ml_markets']:,} Polymarket markets in {v['ml_events']:,} events across {v['ml_folders']} "
        "samples (Bitcoin up-or-down, MLB, World Cup final day, UFC 330, Counter-Strike, New York temperature, "
        "Apple weekly price). Each market is scored at its first two-sided book at or after the stated share of "
        "its recorded life and oriented so the cheaper side is the longshot. AUC checks that the book belongs to "
        "the first listed outcome (0.5 would mean no relation to who won).",
        "",
        "| Snapshot | Markets | Events | AUC | Median spread | Slope b [95% CI] | b, spread at most 10c |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for f in FRACTIONS:
        p = f"ml_{f}"
        L.append(f"| {f.replace('_', ' ')} | {v[f'{p}_n']:,} | {v[f'{p}_events']:,} | {v[f'{p}_auc']:.3f} | "
                 f"{v[f'{p}_median_spread']:.3f} | {v[f'{p}_b']:.2f} [{v[f'{p}_b_ci_low']:.2f}, "
                 f"{v[f'{p}_b_ci_high']:.2f}] | {v[f'{p}_tight_b']:.2f} [{v[f'{p}_tight_b_ci_low']:.2f}, "
                 f"{v[f'{p}_tight_b_ci_high']:.2f}] (n = {v[f'{p}_tight_n']:,}) |")
    L += [
        "",
        "### Bets on longshots under 15% (by mid)",
        "",
        "Back longshot buys the cheap side at its ask. Back favourite buys the other side at one minus the "
        "longshot's bid. \"mid\" is the hypothetical trade at the midpoint with no fee.",
        "",
        "| Snapshot | Bet | Price | Fee rate | Bets | Return [95% CI] |",
        "|---|---|---|---|---:|---|",
    ]
    for _, r in strat.iterrows():
        L.append(f"| {r['snapshot'].replace('_', ' ')} | {r['bet'].replace('_', ' ').replace(' 2c up', ' (longshots 2c and up)')} | {r['price']} | "
                 f"{r['fee_rate']} | {r['n']:,} | {_pct(r['return'])} [{_pct(r['lo'])}, {_pct(r['hi'])}] |")
    p = f"ml_{HEADLINE}"
    L += [
        "",
        f"### Where the outcome falls against the book ({HEADLINE.replace('_', ' ')})",
        "",
        "If the longshot wins less often than its bid, selling it at the bid (backing the favourite at the ask) "
        "made money before fees. If it wins more often than its ask, buying it did.",
        "",
        "| Longshot mid | Markets | Events | Bid | Mid | Ask | Longshot won |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in buckets.iterrows():
        L.append(f"| {r['bucket']} | {r['n']:,} | {r['events']:,} | {r['bid']:.3f} | {r['mid']:.3f} | "
                 f"{r['ask']:.3f} | {r['win_rate']:.3f} |")
    L += ["", "| Sample | Markets | Median spread |", "|---|---:|---:|"]
    for f in ml.FOLDERS:
        if f"{p}_{f}_n" in v:
            L.append(f"| {f} | {v[f'{p}_{f}_n']:,} | {v[f'{p}_{f}_median_spread']:.3f} |")
    L += [
        "",
        "Scope: one week-sized slice of mostly sports and crypto markets that resolve within hours, not the "
        "long-dated questions of tracks 1 and 2. A taker crossing the spread is modelled; a maker resting at "
        "the bid is not, because snapshots cannot show whether a resting order would have filled.",
        "",
    ]
    return "\n".join(L)

"""Track 12. One World Cup, four venues: were draws mispriced, and which venue was right?

pm-watcher's archive holds every venue's closing price for home win, draw and
away win on all 104 matches of the 2026 World Cup. Its own recap reports that
"draws were overpriced": priced at about 28%, they happened 19% of the time.
That rate divides 20 draws by all 104 matches, but the 32 knockout results are
recorded after extra time and penalties and so can never be draws, while every
venue priced the 90-minute result. This track scores the 72 group matches only,
where the price and the result describe the same thing.

Then the venues. The recap ranks them by Brier score on whichever matches each
listed, which mixes easy and hard matches. Here every comparison is paired, on
the matches both venues priced, with a match bootstrap.

Scores use each venue's three prices normalised to sum to 1. The Brier score
is the three-outcome version (0 is perfect, 2/3 is what 1/3 each would score on
average). Log loss is reported beside it. The consensus is the average of the
normalised prices of the venues that priced the match.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from .. import results, stats
from ..sources import pmwatcher as pw

N_BOOT = 4000
EPS = 1e-3


def brier(d: pd.DataFrame) -> np.ndarray:
    return sum((d[k].to_numpy(float) - (d["y"] == k).to_numpy(float)) ** 2 for k in pw.OUTCOMES)


def logloss(d: pd.DataFrame) -> np.ndarray:
    p = np.select([d["y"] == k for k in pw.OUTCOMES], [d[k] for k in pw.OUTCOMES])
    return -np.log(np.clip(p.astype(float), EPS, 1))


def boot_mean(x: np.ndarray, seed: int = 0) -> tuple[float, float, float]:
    x = np.asarray(x, float)
    draws = np.array([x[i].mean() for i in stats.fast_index_bootstrap(len(x), N_BOOT, seed)])
    lo, hi = stats.ci(draws)
    return float(x.mean()), lo, hi


def consensus(c: pd.DataFrame) -> pd.DataFrame:
    return c.groupby("id").agg(H=("H", "mean"), D=("D", "mean"), A=("A", "mean"), y=("y", "first"),
                               venues=("venue", "size")).reset_index()


def _put(v: dict, key: str, triple: tuple[float, float, float]) -> None:
    v[key], v[f"{key}_ci_low"], v[f"{key}_ci_high"] = triple


def run(write: bool = True) -> dict:
    g = pw.games()
    c = pw.closing()
    v: dict = {"matches": int(len(g)), "group_matches": int((g["stage"] == "group").sum()),
               "knockout_matches": int((g["stage"] == "knockout").sum()),
               "knockout_level_scores": int(g.loc[g["stage"] == "knockout", "level"].sum()),
               "draws_all": int((g["y"] == "D").sum())}
    v["archive_draw_rate"] = v["draws_all"] / v["matches"]
    allc = consensus(c)
    v["archive_draw_implied"] = float(allc["D"].mean())
    v["knockout_draw_implied"] = float(allc.loc[allc["id"].isin(g.loc[g["stage"] == "knockout", "id"]), "D"].mean())

    grp = c[c["stage"] == "group"].copy()
    grp["brier"], grp["logloss"] = brier(grp), logloss(grp)
    cons = consensus(grp)
    cons["brier"], cons["logloss"] = brier(cons), logloss(cons)
    v["group_draws"] = int((cons["y"] == "D").sum())
    v["group_draw_rate"] = float((cons["y"] == "D").mean())
    v["group_draw_implied"] = float(cons["D"].mean())
    _put(v, "group_draw_gap", boot_mean((cons["y"] == "D").astype(float) - cons["D"]))
    for venue, d in grp.groupby("venue"):
        v[f"{venue}_n"] = int(len(d))
        v[f"{venue}_overround"] = float(d["overround"].mean())
        v[f"{venue}_draw_implied"] = float(d["D"].mean())
        _put(v, f"{venue}_draw_gap", boot_mean((d["y"] == "D").astype(float) - d["D"], seed=1))
        v[f"{venue}_brier_own_matches"] = float(d["brier"].mean())

    # Paired comparisons on the matches every venue priced.
    wide = grp.pivot_table(index="id", columns="venue", values="brier")
    wide_ll = grp.pivot_table(index="id", columns="venue", values="logloss")
    common = wide[list(pw.VENUES)].dropna()
    ids = common.index
    v["common_matches"] = int(len(ids))
    cc = cons.set_index("id").loc[ids]
    four = grp[grp["id"].isin(ids)]
    cons4 = consensus(four)
    cons4["brier"], cons4["logloss"] = brier(cons4), logloss(cons4)
    cons4 = cons4.set_index("id").loc[ids]
    for venue in pw.VENUES:
        _put(v, f"common_{venue}_brier", boot_mean(common[venue].to_numpy()))
        v[f"common_{venue}_logloss"] = float(wide_ll.loc[ids, venue].mean())
    _put(v, "common_consensus_brier", boot_mean(cons4["brier"].to_numpy()))
    v["common_consensus_logloss"] = float(cons4["logloss"].mean())
    best = min(pw.VENUES, key=lambda x: v[f"common_{x}_brier"])
    worst = max(pw.VENUES, key=lambda x: v[f"common_{x}_brier"])
    v["common_best_venue"], v["common_worst_venue"] = best, worst
    pairs, excl = 0, 0
    for a, b in combinations(pw.VENUES, 2):
        t = boot_mean(common[a].to_numpy() - common[b].to_numpy(), seed=2)
        _put(v, f"common_{a}_minus_{b}_brier", t)
        pairs += 1
        excl += (t[1] > 0) or (t[2] < 0)
    v["common_pairs"], v["common_pairs_excluding_zero"] = pairs, int(excl)
    _put(v, "common_consensus_minus_best_brier", boot_mean(cons4["brier"].to_numpy() - common[best].to_numpy(), 3))
    _put(v, "common_consensus_minus_worst_brier",
         boot_mean(cons4["brier"].to_numpy() - common[worst].to_numpy(), 3))
    # The two regulated-or-largest venues on every match both priced.
    kp = wide[["kalshi", "polymarket"]].dropna()
    v["kalshi_polymarket_matches"] = int(len(kp))
    _put(v, "kalshi_minus_polymarket_brier", boot_mean(kp["kalshi"].to_numpy() - kp["polymarket"].to_numpy(), 4))
    # A uniform forecast, as a floor.
    v["uniform_brier"] = 2 / 3
    if write:
        results.write("worldcup", v, "observed",
                      "pm-watcher closing 1X2 prices on the 2026 World Cup's 72 group matches; paired match bootstrap.")
        results.report("track12_worldcup", render(v))
    return {"values": v}


def _f(x: float, d: int = 3) -> str:
    return f"{x:+.{d}f}".replace("-", "−")


def _ci(v: dict, k: str, d: int = 3, sign: bool = True) -> str:
    f = (lambda x: _f(x, d)) if sign else (lambda x: f"{x:.{d}f}")
    return f"{f(v[k])} [{f(v[k + '_ci_low'])}, {f(v[k + '_ci_high'])}]"


def render(v: dict) -> str:
    L = [
        "# Track 12: one World Cup, four venues",
        "",
        "Generated by `seventypercent worldcup`. Every figure is in `results/worldcup.json`.",
        "",
        "## Draws",
        "",
        f"The archive's {v['matches']} results include {v['knockout_matches']} knockout matches, of which "
        f"{v['knockout_level_scores']} are recorded level: results include extra time and penalties. The venues priced "
        f"the 90-minute result, with a draw at {v['knockout_draw_implied']:.0%} on average in those matches. Dividing "
        f"{v['draws_all']} draws by all {v['matches']} matches gives the archive's {v['archive_draw_rate']:.1%}.",
        "",
        f"On the {v['group_matches']} group matches, where the result is the 90-minute result, {v['group_draws']} were "
        f"draws ({v['group_draw_rate']:.1%}) against a consensus price of {v['group_draw_implied']:.1%}. Realised minus "
        f"priced: {_ci(v, 'group_draw_gap')}.",
        "",
        "| Venue | Group matches priced | Prices sum to | Draw priced | Realised minus priced [95% CI] | Brier, own matches |",
        "|---|---:|---:|---:|---|---:|",
    ]
    for x in pw.VENUES:
        L.append(f"| {x} | {v[f'{x}_n']} | {v[f'{x}_overround']:.2f} | {v[f'{x}_draw_implied']:.1%} | "
                 f"{_ci(v, f'{x}_draw_gap')} | {v[f'{x}_brier_own_matches']:.3f} |")
    L += [
        "",
        "The last column is the archive's kind of ranking: each venue on the matches it listed. It is not a fair "
        "comparison; the next table is.",
        "",
        f"## Venues on the same {v['common_matches']} matches",
        "",
        "| Venue | Brier [95% CI] | Log loss |",
        "|---|---|---:|",
    ]
    for x in (*pw.VENUES, "consensus"):
        L.append(f"| {x} | {_ci(v, f'common_{x}_brier', sign=False)} | {v[f'common_{x}_logloss']:.3f} |")
    L += ["", f"A forecast of one third each scores {v['uniform_brier']:.3f}.", "",
          "| Pair | Brier difference [95% CI] |", "|---|---|"]
    for a, b in combinations(pw.VENUES, 2):
        L.append(f"| {a} minus {b} | {_ci(v, f'common_{a}_minus_{b}_brier')} |")
    L += [
        "",
        f"{v['common_pairs_excluding_zero']} of {v['common_pairs']} pairwise intervals exclude zero. The consensus "
        f"minus the best venue ({v['common_best_venue']}): {_ci(v, 'common_consensus_minus_best_brier')}; minus the "
        f"worst ({v['common_worst_venue']}): {_ci(v, 'common_consensus_minus_worst_brier')}.",
        "",
        f"Kalshi minus Polymarket on all {v['kalshi_polymarket_matches']} group matches both priced: "
        f"{_ci(v, 'kalshi_minus_polymarket_brier')}.",
        "",
        "Scope: one tournament's group stage. Venues report different kinds of price (last trade, displayed "
        "price, share of market capitalisation), each normalised to sum to 1. Closing prices only.",
        "",
    ]
    return "\n".join(L)

"""Track 6. 457 races are not 457 independent calibration trials.

Kalshi priced every 2026 House, Senate and governor race on election day. The
favourite won 440 of the 457 settled races, while the prices implied about 30
upsets. Read race by race, that says Kalshi was underconfident. But races share
one national environment: if the national vote breaks two points one way,
dozens of races move together.

The track tests both readings.

* Independence: the number of upsets is a Poisson-binomial variable with the
  favourites' prices. How surprising are 17 upsets, and the split between
  parties?
* One national swing: each race's Democratic margin is ``m_i + S + e_i`` with
  a shared shock ``S`` and race noise ``e_i``, scaled so that every race is
  still priced correctly on its own (``P(D) = Phi(m_i)`` with
  ``var(S) + var(e) = 1``). ``rho = var(S)`` is the share of uncertainty that is
  national. For each rho the track simulates the count of upsets and the
  Democratic and Republican upset counts, and asks whether what happened is
  ordinary.

A third cycle (added in 0.7): 2016 on PredictIt, 29 Senate and House races
scored against the official returns, and a test of whether backing PredictIt's
favourites (2016 and 2018) or Kalshi's (2026) paid after each venue's fees.

A second cycle (added in 0.6): the 2018 midterms on PredictIt, 107 House and
Senate races priced at the close on the eve of the election, next to
FiveThirtyEight's final forecasts for the same races. The same counts and
simulations are run, and the market and the model are scored on the same
races with a race bootstrap.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .. import results, stats
from ..sources import midterms
from ..sources import midterms2016, midterms2018

RHOS = (0.0, 0.02, 0.05, 0.1, 0.2, 0.3)
N_SIM = 20_000


HEAVY = 0.90


def simulate(p_dem: np.ndarray, fav_dem: np.ndarray, rho: float, n_sim: int = N_SIM, seed: int = 0,
             heavy: np.ndarray | None = None):
    rng = np.random.default_rng(seed)
    m = norm.ppf(np.clip(p_dem, 1e-4, 1 - 1e-4))
    S = rng.normal(0, np.sqrt(rho), (n_sim, 1))
    e = rng.normal(0, np.sqrt(1 - rho), (n_sim, len(m)))
    dem_wins = (m + S + e) > 0
    upset = dem_wins != fav_dem
    hv = upset[:, heavy].sum(1) if heavy is not None else None
    return upset.sum(1), (upset & fav_dem).sum(1), (upset & ~fav_dem).sum(1), hv


def run(write: bool = True) -> dict:
    r = midterms.races()
    p_fav = r["p_fav"].to_numpy()
    fav_dem = (r["favored"] == "D").to_numpy()
    upsets = int((1 - r["fav_won"]).sum())
    up_d = int(((1 - r["fav_won"]) * fav_dem).sum())
    up_r = upsets - up_d
    implied = float((1 - p_fav).sum())
    implied_d = float((1 - p_fav[fav_dem]).sum())
    implied_r = float((1 - p_fav[~fav_dem]).sum())
    dist = stats.poisson_binomial(1 - p_fav)
    p_le = float(dist[: upsets + 1].sum())
    dist_d = stats.poisson_binomial(1 - p_fav[fav_dem])
    dist_r = stats.poisson_binomial(1 - p_fav[~fav_dem])
    p_d_le = float(dist_d[: up_d + 1].sum())
    p_r_ge = float(dist_r[up_r:].sum())

    fit = stats.recalibration(r["p_dem"], r["y_dem"])
    heavy = p_fav >= HEAVY
    heavy_upsets = int((1 - r["fav_won"].to_numpy())[heavy].sum())
    heavy_implied = float((1 - p_fav[heavy]).sum())
    # Underdogs at 3 cents or less sit near the price floor, where a contract
    # cannot trade much lower however unlikely the upset. Excluding them checks
    # that the missing upsets are not a tick-size artefact.
    mid = heavy & ((1 - p_fav) > 0.03)
    mid_upsets = int((1 - r["fav_won"].to_numpy())[mid].sum())
    mid_implied = float((1 - p_fav[mid]).sum())
    buckets = []
    for lo, hi in ((0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)):
        b = (p_fav >= lo) & (p_fav < hi)
        buckets.append({"lo": lo, "hi": min(hi, 1.0), "n": int(b.sum()), "implied": float((1 - p_fav[b]).sum()),
                        "upsets": int((1 - r["fav_won"].to_numpy())[b].sum())})
    sims = []
    for rho in RHOS:
        tot, ud, ur, hv = simulate(r["p_dem"].to_numpy(), fav_dem, rho, heavy=heavy)
        _, _, _, hm = simulate(r["p_dem"].to_numpy(), fav_dem, rho, heavy=mid)
        sims.append({
            "rho": rho,
            "p_total_le": float((tot <= upsets).mean()),
            "p_split_as_extreme": float(((ud <= up_d) & (ur >= up_r)).mean()),
            "total_p05": float(np.percentile(tot, 5)), "total_p95": float(np.percentile(tot, 95)),
            "sd_total": float(tot.std()),
            "p_heavy_le": float((hv <= heavy_upsets).mean()),
            "p_mid_le": float((hm <= mid_upsets).mean()),
        })
    # Effective number of independent races: n such that a binomial with the mean
    # upset rate has the simulated variance at rho = 0.1.
    base_var = float(((1 - p_fav) * p_fav).sum())
    eff = {s["rho"]: len(r) * base_var / s["sd_total"] ** 2 for s in sims if s["sd_total"] > 0}
    # Implied national swing: the S that makes the expected number of Democratic
    # wins equal to what happened, with rho = 0.1.
    m = norm.ppf(np.clip(r["p_dem"].to_numpy(), 1e-4, 1 - 1e-4))
    target = r["y_dem"].sum()
    grid = np.linspace(-1.5, 1.5, 601)
    expected = [norm.cdf((m + s) / np.sqrt(0.9)).sum() for s in grid]
    s_hat = float(grid[int(np.argmin(np.abs(np.array(expected) - target)))])

    values = {
        "n_races": int(len(r)), "n_listed": 475, "upsets": upsets, "fav_won": int(r["fav_won"].sum()),
        "implied_upsets": implied, "upsets_dem_fav": up_d, "upsets_rep_fav": up_r,
        "implied_dem_fav": implied_d, "implied_rep_fav": implied_r,
        "n_dem_fav": int(fav_dem.sum()), "n_rep_fav": int((~fav_dem).sum()),
        "indep_p_total_le": p_le, "indep_p_dem_le": p_d_le, "indep_p_rep_ge": p_r_ge,
        "slope_b": fit.b, "slope_a": fit.a,
        "swing_hat_sd_units": s_hat,
        "share_of_upsets_one_direction": up_r / upsets if upsets else float("nan"),
        "n_heavy": int(heavy.sum()), "heavy_upsets": heavy_upsets, "heavy_implied": heavy_implied,
        "indep_p_heavy_le": float(stats.poisson_binomial(1 - p_fav[heavy])[: heavy_upsets + 1].sum()),
        "overround_median": float(r["overround"].median()),
        "n_mid": int(mid.sum()), "mid_upsets": mid_upsets, "mid_implied": mid_implied,
        "indep_p_mid_le": float(stats.poisson_binomial(1 - p_fav[mid])[: mid_upsets + 1].sum()),
    }
    for s in sims:
        k = f"rho{s['rho']}"
        values[f"{k}_p_total_le"] = s["p_total_le"]
        values[f"{k}_p_split"] = s["p_split_as_extreme"]
        values[f"{k}_total_p05"] = s["total_p05"]
        values[f"{k}_total_p95"] = s["total_p95"]
        values[f"{k}_p_heavy_le"] = s["p_heavy_le"]
        values[f"{k}_p_mid_le"] = s["p_mid_le"]
    for rho, n in eff.items():
        values[f"rho{rho}_effective_n"] = n
    sims18 = cycle_2018(values)
    sims16 = cycle_2016(values)
    predictit_fees(values)
    if write:
        results.write("correlated", values, "observed",
                      "Kalshi 2026 midterm election-day prices; Poisson-binomial under independence, simulation "
                      "under a shared national shock.")
        results.report("track6_correlated", render(values, sims, buckets) + render_2018(values, sims18)
                       + render_2016(values, sims16) + render_fees(values))
    return {"values": values, "sims": sims}


FTE_VERSIONS = ("classic", "deluxe", "lite")
N_BOOT_2018 = 5000


def _counts(r: pd.DataFrame, v: dict, pre: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    p_fav = r["p_fav"].to_numpy()
    fav_dem = (r["favored"] == "D").to_numpy()
    upset = 1 - r["fav_won"].to_numpy()
    heavy = p_fav >= HEAVY
    v[f"{pre}_n_races"] = int(len(r))
    v[f"{pre}_fav_won"] = int(r["fav_won"].sum())
    v[f"{pre}_upsets"] = int(upset.sum())
    v[f"{pre}_implied_upsets"] = float((1 - p_fav).sum())
    v[f"{pre}_indep_p_total_le"] = float(stats.poisson_binomial(1 - p_fav)[: int(upset.sum()) + 1].sum())
    v[f"{pre}_indep_p_total_ge"] = float(stats.poisson_binomial(1 - p_fav)[int(upset.sum()):].sum())
    v[f"{pre}_upsets_dem_fav"] = int(upset[fav_dem].sum())
    v[f"{pre}_upsets_rep_fav"] = int(upset[~fav_dem].sum())
    v[f"{pre}_implied_dem_fav"] = float((1 - p_fav[fav_dem]).sum())
    v[f"{pre}_implied_rep_fav"] = float((1 - p_fav[~fav_dem]).sum())
    v[f"{pre}_n_heavy"] = int(heavy.sum())
    v[f"{pre}_heavy_upsets"] = int(upset[heavy].sum())
    v[f"{pre}_heavy_implied"] = float((1 - p_fav[heavy]).sum())
    v[f"{pre}_indep_p_heavy_le"] = float(stats.poisson_binomial(1 - p_fav[heavy])[: int(upset[heavy].sum()) + 1].sum())
    v[f"{pre}_slope_b"] = stats.recalibration(r["p_dem"], r["y_dem"]).b
    return p_fav, fav_dem, heavy


def cycle_2018(v: dict) -> list[dict]:
    """PredictIt's 2018 eve-of-election prices, and FiveThirtyEight's forecasts on the same races."""
    r = midterms2018.races()
    p_fav, fav_dem, heavy = _counts(r, v, "y2018")
    v["y2018_n_markets"] = int(len(midterms2018.markets()))
    v["y2018_overround_median"] = float(r["overround"].median())
    sims = []
    for rho in RHOS:
        tot, ud, ur, hv = simulate(r["p_dem"].to_numpy(), fav_dem, rho, heavy=heavy, seed=1)
        s = {"rho": rho, "p_total_le": float((tot <= v["y2018_upsets"]).mean()),
             "p_heavy_le": float((hv <= v["y2018_heavy_upsets"]).mean())}
        sims.append(s)
        v[f"y2018_rho{rho}_p_total_le"] = s["p_total_le"]
        v[f"y2018_rho{rho}_p_heavy_le"] = s["p_heavy_le"]
    # The same counts at the previous day's close, a check on one-off last trades.
    _counts(midterms2018.races(pd.Timestamp("2018-11-04")), v, "y2018_nov4")
    # Market against model on the same races, Brier score, race bootstrap.
    y = r["y_dem"].to_numpy(float)
    bm = (r["p_dem"].to_numpy() - y) ** 2
    v["y2018_brier_market"] = float(bm.mean())
    rng = np.random.default_rng(2018)
    picks = [rng.integers(0, len(y), len(y)) for _ in range(N_BOOT_2018)]
    for ver in FTE_VERSIONS:
        bf = (r[f"p538_{ver}"].to_numpy() - y) ** 2
        d = bm - bf
        v[f"y2018_brier_538_{ver}"] = float(bf.mean())
        v[f"y2018_market_minus_538_{ver}"] = float(d.mean())
        v[f"y2018_market_minus_538_{ver}_ci_low"], v[f"y2018_market_minus_538_{ver}_ci_high"] = stats.ci(
            np.array([d[i].mean() for i in picks]))
    # The model on every race it forecast, as context for the heavy favourites.
    f = midterms2018.fivethirtyeight()
    f = f[f["uncalled"] == 0]
    pf = f["p538_classic"].where(f["p538_classic"] >= 0.5, 1 - f["p538_classic"]).to_numpy()
    won = ((f["p538_classic"] >= 0.5) == (f["y_dem"] == 1)).to_numpy()
    hv = (pf >= HEAVY) & (pf < 1)
    v["y2018_538_n_races"] = int(len(f))
    v["y2018_538_n_heavy"] = int(hv.sum())
    v["y2018_538_heavy_upsets"] = int((~won[hv]).sum())
    v["y2018_538_heavy_implied"] = float((1 - pf[hv]).sum())
    v["y2018_538_indep_p_heavy_le"] = float(
        stats.poisson_binomial(1 - pf[hv])[: int((~won[hv]).sum()) + 1].sum())
    return sims


PI_PROFIT_FEE, PI_WITHDRAWAL_FEE = 0.10, 0.05
KALSHI_TAKER = 0.07


def cycle_2016(v: dict) -> list[dict]:
    """PredictIt's 2016 eve-of-election prices on 29 congressional races, scored against the official returns."""
    r = midterms2016.races()
    p_fav, fav_dem, heavy = _counts(r, v, "y2016")
    v["y2016_n_senate"] = int((r["kind"] == "party").sum())
    v["y2016_n_house"] = int((r["kind"] == "incumbent").sum())
    up_d, up_r = v["y2016_upsets_dem_fav"], v["y2016_upsets_rep_fav"]
    v["y2016_n_dem_fav"] = int(fav_dem.sum())
    v["y2016_indep_p_dem_ge"] = float(
        stats.poisson_binomial(1 - p_fav[fav_dem])[up_d:].sum())
    sims = []
    for rho in RHOS:
        tot, ud, ur, _ = simulate(r["p_dem"].to_numpy(), fav_dem, rho, heavy=heavy, seed=2)
        s = {"rho": rho, "p_total_ge": float((tot >= v["y2016_upsets"]).mean()),
             "p_dem_ge": float((ud >= up_d).mean())}
        sims.append(s)
        v[f"y2016_rho{rho}_p_total_ge"] = s["p_total_ge"]
        v[f"y2016_rho{rho}_p_dem_ge"] = s["p_dem_ge"]
    # FiveThirtyEight's 2018 outcomes against the official returns, race by race.
    c = midterms2016.check_2018()
    v["y2018_returns_checked"] = int(len(c))
    v["y2018_returns_disagree"] = int((c["y_dem_538"] != c["y_dem_returns"]).sum())
    return sims


def _fav_returns(r: pd.DataFrame) -> dict[str, np.ndarray]:
    """Return per dollar of backing each race's favourite, and its underdog, at the close, with and without fees."""
    p = r["p_fav"].to_numpy()
    w = r["fav_won"].to_numpy()
    out = {}
    for side, price, win in (("favourite", p, w), ("underdog", 1 - p, 1 - w)):
        gross = np.where(win == 1, 1 / price - 1, -1.0)
        net = np.where(win == 1, (1 - PI_PROFIT_FEE) * (1 - price) / price, -1.0)
        out[f"{side}_none"] = gross
        out[f"{side}_profit_fee"] = net
        out[f"{side}_both_fees"] = (1 + net) * (1 - PI_WITHDRAWAL_FEE) - 1
    return out


def predictit_fees(v: dict) -> None:
    """Did backing PredictIt's favourites pay once PredictIt's own fees are taken?

    PredictIt took 10% of the profit on a winning contract and 5% of every withdrawal. A fee band of that width
    lets prices sit short of the true probability without anyone being able to profit from correcting them, so
    underconfidence that does not survive the fees is not money left on the table.
    """
    r = pd.concat([midterms2016.races().assign(cycle=2016), midterms2018.races().assign(cycle=2018)],
                  ignore_index=True)
    v["pi_n_races"] = int(len(r))
    rets = _fav_returns(r)
    rng = np.random.default_rng(2016)
    # Resample races within each cycle, so each bootstrap sample keeps the two cycles' sizes.
    idx = [np.flatnonzero(r["cycle"].to_numpy() == c) for c in (2016, 2018)]
    picks = [np.concatenate([rng.choice(i, len(i)) for i in idx]) for _ in range(N_BOOT_2018)]
    for k, x in rets.items():
        v[f"pi_{k}"] = float(x.mean())
        v[f"pi_{k}_ci_low"], v[f"pi_{k}_ci_high"] = stats.ci(np.array([x[i].mean() for i in picks]))
    for c in (2016, 2018):
        m = r["cycle"].to_numpy() == c
        for k in ("favourite_none", "favourite_profit_fee"):
            v[f"pi{c}_{k}"] = float(rets[k][m].mean())
    v["pi_fav_win_rate"] = float(r["fav_won"].mean())
    v["pi_fav_mean_price"] = float(r["p_fav"].mean())
    v["pi_fav_breakeven_after_profit_fee"] = float(
        (r["p_fav"] / (r["p_fav"] + (1 - PI_PROFIT_FEE) * (1 - r["p_fav"]))).mean())

    # The same bet on Kalshi in 2026, at Kalshi's taker fee of 0.07 x p x (1 - p) per contract.
    k = midterms.races()
    p = k["p_fav"].to_numpy()
    w = k["fav_won"].to_numpy()
    picks = [rng.integers(0, len(p), len(p)) for _ in range(N_BOOT_2018)]
    for name, m in (("all", np.ones(len(p), bool)), ("heavy", p >= HEAVY)):
        for fee_name, fee in (("none", 0.0), ("taker", KALSHI_TAKER * p * (1 - p))):
            x = np.where(m, w / (p + fee) - 1, np.nan)
            key = f"kalshi_{name}_{fee_name}"
            v[key] = float(np.nanmean(x))
            v[f"{key}_ci_low"], v[f"{key}_ci_high"] = stats.ci(np.array([np.nanmean(x[i]) for i in picks]))
        v[f"kalshi_{name}_n"] = int(m.sum())
        # How many of these favourites would have had to lose, at the average stake's payout, to wipe the return out.
        cost = p + KALSHI_TAKER * p * (1 - p)
        v[f"kalshi_{name}_breakeven_losses"] = float(np.nansum(np.where(m, w / cost - 1, np.nan))
                                                     / np.mean(1 / cost[m]))
        v[f"kalshi_{name}_implied_upsets"] = float((1 - p[m]).sum())


def render_2016(v: dict, sims: list[dict]) -> str:
    L = [
        "## A third cycle, the other way: 2016 on PredictIt",
        "",
        f"PredictIt's 2016 congressional markets cover {v['y2016_n_races']} races that can be scored: "
        f"{v['y2016_n_senate']} Senate seats (which party wins) and {v['y2016_n_house']} House incumbents (re-elected "
        "or not), priced at the close on November 7, 2016. Outcomes are the official returns as compiled by the "
        "MIT Election Data and Science Lab (rules in `sources/midterms2016.py`).",
        "",
        "| | Races | Favourite won | Upsets implied | Upsets | P(this many or more), independent |",
        "|---|---:|---:|---:|---:|---:|",
        f"| All | {v['y2016_n_races']} | {v['y2016_fav_won']} | {v['y2016_implied_upsets']:.1f} | {v['y2016_upsets']} | "
        f"{v['y2016_indep_p_total_ge']:.3f} |",
        f"| Democratic favourite | {v['y2016_n_dem_fav']} | {v['y2016_n_dem_fav'] - v['y2016_upsets_dem_fav']} | "
        f"{v['y2016_implied_dem_fav']:.1f} | {v['y2016_upsets_dem_fav']} | {v['y2016_indep_p_dem_ge']:.4f} |",
        f"| Republican favourite | {v['y2016_n_races'] - v['y2016_n_dem_fav']} | "
        f"{v['y2016_n_races'] - v['y2016_n_dem_fav'] - v['y2016_upsets_rep_fav']} | "
        f"{v['y2016_implied_rep_fav']:.1f} | {v['y2016_upsets_rep_fav']} | |",
    ]
    L += [
        "",
        "The miss ran one way: Democratic favourites lost far more often than their prices said and Republican "
        "favourites almost never did, the signature of one national swing rather than a general lean in the "
        f"prices. Race-by-race slope b = {v['y2016_slope_b']:.2f}.",
        "",
        "| rho | P(this many upsets or more) | P(this many upsets of Democratic favourites or more) |",
        "|---:|---:|---:|",
        *[f"| {s['rho']:.2f} | {s['p_total_ge']:.3f} | {s['p_dem_ge']:.3f} |" for s in sims],
        "",
        f"FiveThirtyEight's 2018 outcomes, checked against the same official returns, agree on "
        f"{v['y2018_returns_checked'] - v['y2018_returns_disagree']} of the {v['y2018_returns_checked']} scored races "
        "that are not special elections.",
        "",
    ]
    return "\n".join(L)


def render_fees(v: dict) -> str:
    def row(label, k):
        return (f"| {label} | {v[f'pi_{k}']:+.1%} [{v[f'pi_{k}_ci_low']:+.1%}, {v[f'pi_{k}_ci_high']:+.1%}] |")
    L = [
        "## Did PredictIt's favourites pay after its fees?",
        "",
        f"One dollar on each race's favourite at the eve-of-election close, {v['pi_n_races']} races across 2016 "
        "and 2018. PredictIt took 10% of the profit on a winning contract and 5% of each withdrawal. Prices are "
        "closing trades (normalised for party markets), not the ask a buyer would have paid, so these returns are "
        "an upper bound. Interval: 5,000 resamples of races within each cycle.",
        "",
        "| Bet | Return per dollar [95% CI] |",
        "|---|---|",
        row("Favourite, no fees", "favourite_none"),
        row("Favourite, after the profit fee", "favourite_profit_fee"),
        row("Favourite, after both fees", "favourite_both_fees"),
        row("Underdog, no fees", "underdog_none"),
        row("Underdog, after both fees", "underdog_both_fees"),
        "",
        f"By cycle, before fees: 2016 {v['pi2016_favourite_none']:+.1%}, 2018 {v['pi2018_favourite_none']:+.1%}. "
        f"Favourites won {v['pi_fav_win_rate']:.1%} of races at an average price of {v['pi_fav_mean_price']:.1%}; "
        f"after the profit fee a favourite at those prices needed to win {v['pi_fav_breakeven_after_profit_fee']:.1%} "
        "of the time to break even.",
        "",
        "The same bet on Kalshi's 2026 election-day prices, at Kalshi's taker fee of 0.07 x p x (1 - p) per contract "
        "(before rounding up to the cent). The prices are the normalised election-day prices this track scores, not "
        "asks, so these are upper bounds too.",
        "",
        "| Bet | Races | No fee | After taker fee |",
        "|---|---:|---|---|",
        *[f"| {lab} | {v[f'kalshi_{n}_n']} | "
          + " | ".join(f"{v[f'kalshi_{n}_{f}']:+.1%} [{v[f'kalshi_{n}_{f}_ci_low']:+.1%}, "
                       f"{v[f'kalshi_{n}_{f}_ci_high']:+.1%}]" for f in ("none", "taker")) + " |"
          for lab, n in (("Every favourite", "all"), ("Favourites at 90% or more", "heavy"))],
        "",
        f"The race bootstrap cannot price a loss that never came: the {v['kalshi_heavy_n']} heavy favourites all won, so "
        "their interval only reflects which prices were drawn. Read instead how many losses the return could absorb: "
        f"after the fee, about {v['kalshi_heavy_breakeven_losses']:.1f} of the heavy favourites would have had to lose "
        f"to bring the return to zero, against {v['kalshi_heavy_implied_upsets']:.1f} that the prices implied. Over "
        f"every favourite, about {v['kalshi_all_breakeven_losses']:.1f} more losses would have done it.",
        "",
    ]
    return "\n".join(L)


def render_2018(v: dict, sims: list[dict]) -> str:
    L = [
        "## A second cycle: the 2018 midterms on PredictIt",
        "",
        f"PredictIt listed {v['y2018_n_markets']} markets on 2018 House and Senate races; {v['y2018_n_races']} map to "
        "a distinct race that was on the ballot between a Democrat and a Republican and was called by December 3, "
        "2018 (rules in `sources/midterms2018.py`). Prices are the close on November 5, 2018; party markets are "
        f"normalised to sum to one (median overround {v['y2018_overround_median']:.1%}). PredictIt listed the "
        "races people wanted to trade, so this sample is the competitive end of the map, unlike Kalshi's 2026 "
        "listing of every race.",
        "",
        "| | Races | Favourite won | Upsets implied | Upsets | P(this few or fewer), independent |",
        "|---|---:|---:|---:|---:|---:|",
        f"| All, Nov 5 close | {v['y2018_n_races']} | {v['y2018_fav_won']} | {v['y2018_implied_upsets']:.1f} | "
        f"{v['y2018_upsets']} | {v['y2018_indep_p_total_le']:.4f} |",
        f"| All, Nov 4 close | {v['y2018_nov4_n_races']} | {v['y2018_nov4_fav_won']} | "
        f"{v['y2018_nov4_implied_upsets']:.1f} | {v['y2018_nov4_upsets']} | {v['y2018_nov4_indep_p_total_le']:.4f} |",
        f"| Favourite at 90% or more, Nov 5 | {v['y2018_n_heavy']} | {v['y2018_n_heavy'] - v['y2018_heavy_upsets']} | "
        f"{v['y2018_heavy_implied']:.1f} | {v['y2018_heavy_upsets']} | {v['y2018_indep_p_heavy_le']:.3f} |",
        "",
        f"Upsets against Democratic favourites: {v['y2018_upsets_dem_fav']} ({v['y2018_implied_dem_fav']:.1f} "
        f"implied); against Republican favourites: {v['y2018_upsets_rep_fav']} ({v['y2018_implied_rep_fav']:.1f} "
        f"implied). Race-by-race slope b = {v['y2018_slope_b']:.2f}.",
        "",
        "| rho | P(this few upsets or fewer) | P(no more upsets among the 90%+ favourites) |",
        "|---:|---:|---:|",
        *[f"| {s['rho']:.2f} | {s['p_total_le']:.3f} | {s['p_heavy_le']:.3f} |" for s in sims],
        "",
        "## The market against FiveThirtyEight's model, same races",
        "",
        "Brier score on the Democratic win, lower is better. Interval: 5,000 resamples of races.",
        "",
        "| Forecast | Brier | Market minus forecast [95% CI] |",
        "|---|---:|---|",
        f"| PredictIt, Nov 5 close | {v['y2018_brier_market']:.3f} | |",
        *[f"| FiveThirtyEight {ver} | {v[f'y2018_brier_538_{ver}']:.3f} | "
          f"{v[f'y2018_market_minus_538_{ver}']:+.3f} [{v[f'y2018_market_minus_538_{ver}_ci_low']:+.3f}, "
          f"{v[f'y2018_market_minus_538_{ver}_ci_high']:+.3f}] |" for ver in FTE_VERSIONS],
        "",
        f"On all {v['y2018_538_n_races']} called races it forecast, FiveThirtyEight's classic model put "
        f"{v['y2018_538_n_heavy']} favourites between 90% and 100% (exclusive). They implied "
        f"{v['y2018_538_heavy_implied']:.1f} upsets and produced {v['y2018_538_heavy_upsets']} "
        f"(P = {v['y2018_538_indep_p_heavy_le']:.3f} if independent).",
        "",
    ]
    return "\n".join(L)


def render(v: dict, sims: list[dict], buckets: list[dict]) -> str:
    L = [
        "# Track 6: correlated outcomes in the 2026 midterms",
        "",
        "Generated by `seventypercent correlated`. Every figure is in `results/correlated.json`.",
        "",
        f"Kalshi listed {v['n_listed']} House, Senate and governor races; {v['n_races']} had settled at the source's "
        f"last check. The election-day favourite won {v['fav_won']} of {v['n_races']}. The prices implied "
        f"{v['implied_upsets']:.1f} upsets; there were {v['upsets']}.",
        "",
        "| Favourite | Races | Upsets implied | Upsets |",
        "|---|---:|---:|---:|",
        f"| Democratic | {v['n_dem_fav']} | {v['implied_dem_fav']:.1f} | {v['upsets_dem_fav']} |",
        f"| Republican | {v['n_rep_fav']} | {v['implied_rep_fav']:.1f} | {v['upsets_rep_fav']} |",
        "",
        "Prices are each race's two-sided quote normalised to sum to one (median overround "
        f"{v['overround_median']:.1%}). The source repository counts implied upsets from the raw favourite price, "
        "so its totals differ slightly from these.",
        "",
        "| Favourite's price | Races | Upsets implied | Upsets |",
        "|---|---:|---:|---:|",
        *[f"| {b['lo']:.0%} to {b['hi']:.0%} | {b['n']} | {b['implied']:.1f} | {b['upsets']} |" for b in buckets],
        "",
        "## Read as independent races",
        "",
        f"If races were independent, {v['upsets']} or fewer upsets would happen with probability "
        f"{v['indep_p_total_le']:.4f}, {v['upsets_dem_fav']} or fewer Democratic-favourite upsets with probability "
        f"{v['indep_p_dem_le']:.2e}, and {v['upsets_rep_fav']} or more Republican-favourite upsets with probability "
        f"{v['indep_p_rep_ge']:.2f}. A race-by-race calibration slope is b = {v['slope_b']:.2f}, which would read "
        "as strong underconfidence.",
        "",
        "## Read as one national swing",
        "",
        "Each race keeps its own correct price; rho is the share of the uncertainty that is national. "
        "Probabilities from 20,000 simulated elections.",
        "",
        f"| rho | P(this few upsets or fewer) | P(a party split this lopsided) | P({v['heavy_upsets']} upsets among the {v['n_heavy']} favourites at 90%+) | 90% range of upsets |",
        "|---:|---:|---:|---:|---|",
    ]
    L[-2] = L[-2].replace(" | 90% range", f" | P({v['mid_upsets']} among the {v['n_mid']} of those with the underdog above 3 cents) | 90% range")
    L[-1] = "|---:|---:|---:|---:|---:|---|"
    for s in sims:
        L.append(f"| {s['rho']:.2f} | {s['p_total_le']:.3f} | {s['p_split_as_extreme']:.4f} | {s['p_heavy_le']:.4f} | {s['p_mid_le']:.4f} | "
                 f"{s['total_p05']:.0f} to {s['total_p95']:.0f} |")
    L += [
        "",
        f"The swing that best explains the result, at rho = 0.1, is {v['swing_hat_sd_units']:+.2f} race-level "
        "standard deviations toward the Democrats. Under a shared shock of that kind the effective number of "
        f"independent races is about {v['rho0.1_effective_n']:.0f}, not {v['n_races']}.",
        "",
        "What this does and does not show. A national swing can explain the party split, but only a large one: "
        "the lopsided split stops being extraordinary once about 30% of the uncertainty is national. It does not explain the missing upsets among heavy "
        f"favourites: {v['n_heavy']} races priced at 90% or more implied {v['heavy_implied']:.1f} upsets and produced "
        f"{v['heavy_upsets']}, which stays unlikely under every rho tested. Nor is it the price floor: the "
        f"{v['n_mid']} of those races whose underdog traded above 3 cents implied {v['mid_implied']:.1f} upsets and "
        f"produced {v['mid_upsets']}. That is the favourite-longshot pattern of "
        "track 2 again, now on real-money election contracts. It is one election, so it cannot by itself say how "
        "often this happens.",
        "",
    ]
    return "\n".join(L)

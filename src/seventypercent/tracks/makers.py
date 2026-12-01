"""Track 11. Who earns the longshot premium: the trader who rests an order, or the one who takes it?

Track 9 showed that a taker who backs favourites against longshots pays about
as much in spread as the mispricing is worth. Someone is on the other side of
every one of those trades. This track follows every trade in Marketlens's
Polymarket sample (1.1 million fills, the same 2,278 markets) and asks what
the resting side, the maker, earned once each market settled.

For each trade, ``c`` is the price the taker paid for the contract they bought
(a taker selling the first outcome at p is buying the second at 1 - p), and
``payoff`` is 1 if that contract won. Per contract, the maker earns c - payoff.
Splitting at the midpoint standing just before the trade:

    maker earnings = (c - mid)       spread captured, always >= 0
                   + (mid - payoff)  what the outcome did to the maker

The second term is the maker's adverse selection when it is negative (takers
knew something) and the longshot premium when it is positive (takers overpaid
for cheap contracts). Polymarket charges makers no fee.

Weights. Per-contract figures weight each trade by its size. A few World Cup
games carry most of the dollars and Bitcoin markets most of the trades, so
both are dropped in turn as robustness checks. Intervals resample events (a
game with its side markets, a fight, an hour of Bitcoin markets).

What this cannot see: who the maker was, whether one maker held both sides,
inventory carried between trades, and rebates. "Maker" means the resting
order in one fill, not a firm.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import results
from ..sources import marketlens as ml

BUCKETS = {"longshot": (0.0, 0.15), "middle": (0.15, 0.85), "favourite": (0.85, 1.0)}
TAKER_FEE = 0.07  # the highest rate track 9 sweeps; makers pay none
N_BOOT = 2000
MIN_EVENTS = 10  # fewer events than this: no interval is shown


def frame() -> pd.DataFrame:
    m = ml.markets()
    def ms(x: pd.Series) -> pd.Series:
        return pd.to_datetime(x, utc=True).astype("datetime64[ms, UTC]").astype("int64")

    m = m.assign(start_ms=ms(m["data_start"]), end_ms=ms(m["resolved_at"]))
    t = ml.trades().merge(m[["market_id", "y", "cluster", "folder", "start_ms", "end_ms"]], on="market_id")
    t = t[(t["price"] > 0) & (t["price"] < 1) & (t["size"] > 0)].copy()
    buy = (t["side"] == "BUY").to_numpy()
    t["c"] = np.where(buy, t["price"], 1 - t["price"])
    t["payoff"] = np.where(buy, t["y"], 1 - t["y"]).astype(float)
    two_sided = t["bid"].notna() & t["ask"].notna() & (t["ask"] > t["bid"])
    mid = (t["bid"] + t["ask"]) / 2
    t["c_mid"] = np.where(buy, mid, 1 - mid)
    t["two_sided"] = two_sided
    t["at_touch"] = np.where(buy, np.isclose(t["price"], t["ask"]), np.isclose(t["price"], t["bid"])) & two_sided
    t["life_frac"] = ((t["t"] - t["start_ms"]) / (t["end_ms"] - t["start_ms"])).clip(0, 1)
    t["bucket"] = pd.cut(t["c"], [0, 0.15, 0.85, 1.0], labels=list(BUCKETS))
    return t.reset_index(drop=True)


class Boot:
    """Ratio-of-sums statistics with an event bootstrap, by multinomial cluster weights."""

    def __init__(self, cluster: pd.Series, seed: int = 0):
        self.codes, uniq = pd.factorize(cluster)
        self.k = len(uniq)
        rng = np.random.default_rng(seed)
        self.w = rng.multinomial(self.k, np.full(self.k, 1 / self.k), size=N_BOOT).astype(float)

    def ratio(self, num: np.ndarray, den: np.ndarray, mask: np.ndarray | None = None) -> tuple[float, float, float]:
        if mask is not None:
            num, den, codes = num[mask], den[mask], self.codes[mask]
        else:
            codes = self.codes
        n = np.bincount(codes, weights=num, minlength=self.k)
        d = np.bincount(codes, weights=den, minlength=self.k)
        if d.sum() == 0:
            return float("nan"), float("nan"), float("nan")
        with np.errstate(invalid="ignore", divide="ignore"):
            draws = (self.w @ n) / (self.w @ d)
        lo, hi = np.nanpercentile(draws, [2.5, 97.5]) if np.isfinite(draws).any() else (np.nan, np.nan)
        return float(n.sum() / d.sum()), float(lo), float(hi)


def measures(t: pd.DataFrame, boot: Boot, mask: np.ndarray, pre: str, v: dict) -> None:
    size, c, pay, cm = (t[k].to_numpy(float) for k in ("size", "c", "payoff", "c_mid"))
    ts = t["two_sided"].to_numpy()
    v[f"{pre}_trades"] = int(mask.sum())
    v[f"{pre}_events"] = int(len(np.unique(boot.codes[mask])))
    v[f"{pre}_usd"] = float((c * size)[mask].sum())
    stats_ = {
        # per contract, size-weighted
        "maker_per_contract": ((c - pay) * size, size, mask),
        "spread_per_contract": ((c - cm) * size, size, mask & ts),
        "outcome_per_contract": ((cm - pay) * size, size, mask & ts),
        # per dollar
        "taker_return": ((pay - c) * size, c * size, mask),
        "taker_return_after_fee": ((pay - c - TAKER_FEE * c * (1 - c)) * size, (c + TAKER_FEE * c * (1 - c)) * size,
                                   mask),
        "maker_return": ((c - pay) * size, (1 - c) * size, mask),
        # per trade, equal weight
        "maker_per_trade": (c - pay, np.ones_like(c), mask),
    }
    for name, (num, den, mk) in stats_.items():
        v[f"{pre}_{name}"], v[f"{pre}_{name}_ci_low"], v[f"{pre}_{name}_ci_high"] = boot.ratio(num, den, mk)


def run(write: bool = True) -> dict:
    t = frame()
    boot = Boot(t["cluster"])
    v = {"trades": int(len(t)), "markets_traded": int(t["market_id"].nunique()), "events": int(t["cluster"].nunique()),
         "usd": float((t["c"] * t["size"]).sum()),
         "share_two_sided": float(t["two_sided"].mean()),
         "share_at_touch": float(t.loc[t["two_sided"], "at_touch"].mean()),
         "share_trades_bitcoin": float(t["folder"].str.startswith("bitcoin").mean())}
    usd = (t["c"] * t["size"]).groupby(t["cluster"]).sum().sort_values(ascending=False)
    v["largest_event_usd_share"] = float(usd.iloc[0] / usd.sum())
    v["world_cup_usd_share"] = float(usd[usd.index.str.startswith("world-cup")].sum() / usd.sum())
    everything = np.ones(len(t), bool)
    measures(t, boot, everything, "all", v)
    for b in BUCKETS:
        measures(t, boot, (t["bucket"] == b).to_numpy(), b, v)
    for name, keep in (("no_bitcoin", ~t["folder"].str.startswith("bitcoin")),
                       ("no_world_cup", ~t["folder"].str.startswith("world-cup"))):
        keep = keep.to_numpy()
        measures(t, boot, keep, f"{name}_all", v)
        for b in ("longshot", "favourite"):
            measures(t, boot, keep & (t["bucket"] == b).to_numpy(), f"{name}_{b}", v)
    life = t["life_frac"].to_numpy()
    for name, mk in (("first_half", life < 0.5), ("last_quarter", life >= 0.75), ("last_tenth", life >= 0.9)):
        measures(t, boot, mk, f"{name}_all", v)
        for b in ("longshot", "favourite"):
            measures(t, boot, mk & (t["bucket"] == b).to_numpy(), f"{name}_{b}", v)
    v["usd_share_last_tenth"] = float(v["last_tenth_all_usd"] / v["all_usd"])
    for f in ml.FOLDERS:
        mk = (t["folder"] == f).to_numpy()
        if mk.any():
            measures(t, boot, mk, f"folder_{f}", v)
    if write:
        results.write("makers", v, "observed",
                      "Every Marketlens trade settled against its outcome, split into spread and outcome; "
                      "event bootstrap.")
        results.report("track11_makers", render(v))
    return {"values": v}


def _c(x: float) -> str:
    return f"{x * 100:+.2f}".replace("-", "−")


def _p(x: float) -> str:
    return f"{x * 100:+.1f}%".replace("-", "−")


def _row(v: dict, pre: str, label: str) -> str:
    few = v[f"{pre}_events"] < MIN_EVENTS

    def ci(k, f):
        if few:
            return f(v[f"{pre}_{k}"])
        return f"{f(v[f'{pre}_{k}'])} [{f(v[f'{pre}_{k}_ci_low'])}, {f(v[f'{pre}_{k}_ci_high'])}]"
    return (f"| {label} | {v[f'{pre}_events']} | {v[f'{pre}_trades']:,} | {v[f'{pre}_usd'] / 1e6:.1f} | {ci('spread_per_contract', _c)} | "
            f"{ci('outcome_per_contract', _c)} | {ci('maker_per_contract', _c)} | {ci('maker_per_trade', _c)} | "
            f"{ci('maker_return', _p)} | "
            f"{ci('taker_return', _p)} | {ci('taker_return_after_fee', _p)} |")


def render(v: dict) -> str:
    head = ("| Trades | Events | Trades | $M | Spread captured, c | Outcome, c | Maker earned, c | Maker per trade, c | "
            "Maker per $ at risk | "
            "Taker per $ | Taker per $, 7% fee |")
    L = [
        "# Track 11: makers and takers",
        "",
        "Generated by `seventypercent makers`. Every figure is in `results/makers.json`.",
        "",
        f"{v['trades']:,} trades in {v['markets_traded']:,} markets and {v['events']} events, "
        f"${v['usd'] / 1e6:.1f}M paid by takers. A two-sided book stood before {v['share_two_sided']:.0%} of trades; "
        f"of those, {v['share_at_touch']:.0%} printed at the best price on the taker's side (a buy at the ask, a sell "
        "at the bid), which confirms that the recorded side is the taker's. "
        f"Bitcoin markets carry {v['share_trades_bitcoin']:.0%} of trades; the two World Cup games carry "
        f"{v['world_cup_usd_share']:.0%} of dollars, the largest single event {v['largest_event_usd_share']:.0%}.",
        "",
        "Spread and outcome are measured on trades with a two-sided book standing, so they need not sum to the maker's "
        "total. Columns in cents per contract (c) are size-weighted. Rows are split by the price the taker paid: under "
        "15 cents the taker bought a longshot and the maker sold it.",
        "",
        head.replace("| Trades |", "| Taker bought |", 1),
        "|---|---:|---:|---:|---|---|---|---|---|---|---|",
        _row(v, "all", "anything"),
        _row(v, "longshot", "a longshot (under 15c)"),
        _row(v, "middle", "15c to 85c"),
        _row(v, "favourite", "a favourite (over 85c)"),
        "",
        "## Without Bitcoin, and without the World Cup",
        "",
        head.replace("| Trades |", "| Sample |", 1),
        "|---|---:|---:|---:|---|---|---|---|---|---|---|",
    ]
    for name, label in (("no_bitcoin", "no Bitcoin"), ("no_world_cup", "no World Cup")):
        for b, bl in (("all", "anything"), ("longshot", "longshot"), ("favourite", "favourite")):
            L.append(_row(v, f"{name}_{b}", f"{label}, {bl}"))
    L += ["", "## Early and late in each market's life", "",
          "Life runs from the start of the recorded book to resolution. Markets often resolve some time after play "
          f"ends, so only {v['usd_share_last_tenth']:.0%} of taker dollars traded in the last tenth.", "",
          head.replace("| Trades |", "| Window |", 1), "|---|---:|---:|---:|---|---|---|---|---|---|---|"]
    for name, label in (("first_half", "first half"), ("last_quarter", "last quarter"), ("last_tenth", "last tenth")):
        for b, bl in (("all", "anything"), ("longshot", "longshot"), ("favourite", "favourite")):
            L.append(_row(v, f"{name}_{b}", f"{label}, {bl}"))
    L += ["", "## By sample", "", f"Intervals are left out where a sample has fewer than {MIN_EVENTS} events.", "", head.replace("| Trades |", "| Sample |", 1), "|---|---:|---:|---:|---|---|---|---|---|---|---|"]
    for f in ml.FOLDERS:
        if f"folder_{f}_trades" in v:
            L.append(_row(v, f"folder_{f}", f))
    L += [
        "",
        "Scope: one sample of mostly short-lived sports and crypto markets, June to September 2026. \"Maker\" is the "
        "resting side of one fill. Maker figures ignore inventory risk between fills and any rebate.",
        "",
    ]
    return "\n".join(L)

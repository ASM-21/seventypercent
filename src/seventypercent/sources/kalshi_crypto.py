"""Kalshi's 15-minute crypto markets, order book every 5 seconds (prieslei's public collection).

Each market asks whether BTC, ETH, SOL or XRP will be above the price it opened
the window at, 15 minutes later. All fifteen UTC days are pinned (Oct 9 to 23,
2026), about 5,600 windows. The upstream licence covers the documentation; the
data comes from Kalshi's public endpoints, so it is fetched at run time and never
committed here.

The dataset has no settlement column. Kalshi settles on the CF Benchmarks
60-second average at close, and the next window's strike (``floor_strike``) is
that same average at the same moment, since one window closes as the next
opens. The outcome is therefore taken as the next window's strike above this
window's strike. Where both exist, it agrees with the last reading of the
average before close in every window that finished at least 1 basis point from
the strike. Windows whose next strike is missing fall back to that last reading
(within 10 seconds of close and at least 1 basis point from the strike). Windows
whose next strike equals their own, to the cent, are dropped as ties.

Versions before 0.6 dropped every window that finished within 1 basis point of
its strike. That drop is a selection on the outcome: it removes coin flips from
markets priced far from 50%, which makes outcomes look more extreme than the
prices and pushes the calibration slope up. The ``legacy_usable`` column keeps
the old rule so the difference can be shown.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from ..registry import SOURCES, require

COLUMNS = ["slot_ts", "series_ticker", "event_ticker", "market_status", "close_ts", "seconds_to_close",
           "floor_strike", "ref_price", "best_bid", "best_ask", "spread", "mid", "bids_vol_l1", "asks_vol_l1",
           "bids_vol_l5", "asks_vol_l5"]
MAX_LAST_READING_S = 10
MIN_MARGIN_BP = 1.0


@lru_cache(maxsize=1)
def book() -> pd.DataFrame:
    parts = [pd.read_parquet(require("kalshi_crypto", p), columns=COLUMNS) for p in sorted(SOURCES["kalshi_crypto"].files)]
    d = pd.concat(parts, ignore_index=True)
    d = d[d["market_status"] == "active"].copy()
    d["asset"] = d["series_ticker"].str.replace("KX", "").str.replace("15M", "")
    return d.reset_index(drop=True)


@lru_cache(maxsize=1)
def outcomes() -> pd.DataFrame:
    """One row per window: the outcome, how it was labelled, and whether it is usable."""
    b = book()
    d = b.dropna(subset=["ref_price", "floor_strike"]).sort_values("slot_ts")
    last = d.groupby("event_ticker", as_index=False).tail(1).copy()
    last["margin_bp"] = (last["ref_price"] / last["floor_strike"] - 1) * 1e4
    last["legacy_usable"] = ((last["seconds_to_close"] <= MAX_LAST_READING_S)
                             & (last["margin_bp"].abs() >= MIN_MARGIN_BP))
    strikes = (b.dropna(subset=["floor_strike"]).groupby("event_ticker", as_index=False)
               .agg(asset=("asset", "first"), close_ts=("close_ts", "first"), strike=("floor_strike", "first")))
    nxt = strikes.assign(close_ts=strikes["close_ts"] - pd.Timedelta(minutes=15))[["asset", "close_ts", "strike"]]
    last = last.merge(strikes[["event_ticker", "strike"]], on="event_ticker")
    last = last.merge(nxt.rename(columns={"strike": "next_strike"}), on=["asset", "close_ts"], how="left")
    has_next = last["next_strike"].notna()
    tie = has_next & (last["next_strike"] == last["strike"])
    last["label"] = np.where(has_next, np.where(tie, "tie", "next_strike"), "last_reading")
    y_next = (last["next_strike"] > last["strike"]).astype(int)
    y_read = (last["margin_bp"] > 0).astype(int)
    last["y"] = np.where(has_next, y_next, y_read)
    last["usable"] = (has_next & ~tie) | (~has_next & last["legacy_usable"])
    return last[["event_ticker", "asset", "close_ts", "y", "margin_bp", "seconds_to_close", "label", "usable",
                 "legacy_usable"]].reset_index(drop=True)


def snapshot(seconds_before_close: int, legacy: bool = False) -> pd.DataFrame:
    """Each usable window's first two-sided book at or after ``seconds_before_close`` before close.

    ``legacy=True`` applies the pre-0.6 rule (drop windows that finished within 1 basis point of the strike).
    """
    d = book()
    d = d[(d["seconds_to_close"] <= seconds_before_close) & d["mid"].notna() & (d["best_ask"] > d["best_bid"])]
    s = d.sort_values("slot_ts").groupby("event_ticker", as_index=False).head(1)
    o = outcomes()
    keep = o["legacy_usable"] if legacy else o["usable"]
    s = s.merge(o.loc[keep, ["event_ticker", "y"]], on="event_ticker")
    s["depth5"] = s["bids_vol_l5"] + s["asks_vol_l5"]
    # The four assets' windows share a close time and move together; resample them as one cluster.
    s["cluster"] = s["close_ts"].astype(str)
    return s.reset_index(drop=True)

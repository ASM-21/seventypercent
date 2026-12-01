"""Kalshi's 15-minute crypto markets, order book every 5 seconds (prieslei's public collection).

Each market asks whether BTC, ETH, SOL or XRP will be above the price it opened
the window at, 15 minutes later. Three full UTC days are pinned (Oct 21 to 23,
2026), about 1,100 windows. The upstream licence covers the documentation; the
data comes from Kalshi's public endpoints, so it is fetched at run time and never
committed here.

The dataset has no settlement column. Kalshi settles on the CF Benchmarks
60-second average, whose last point before close equals the settlement value,
and every row carries that average (``ref_price``). The outcome is therefore
taken as ``ref_price > floor_strike`` at the last reading before close. Windows
whose last reading is more than 10 seconds before close, or within 1 basis
point of the strike, are dropped as unlabelable.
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
    """One row per window: the derived outcome and whether it is usable."""
    d = book().dropna(subset=["ref_price", "floor_strike"]).sort_values("slot_ts")
    last = d.groupby("event_ticker", as_index=False).tail(1).copy()
    last["margin_bp"] = (last["ref_price"] / last["floor_strike"] - 1) * 1e4
    last["y"] = (last["margin_bp"] > 0).astype(int)
    last["usable"] = (last["seconds_to_close"] <= MAX_LAST_READING_S) & (last["margin_bp"].abs() >= MIN_MARGIN_BP)
    return last[["event_ticker", "asset", "close_ts", "y", "margin_bp", "seconds_to_close", "usable"]].reset_index(drop=True)


def snapshot(seconds_before_close: int) -> pd.DataFrame:
    """Each usable window's first two-sided book at or after ``seconds_before_close`` before close."""
    d = book()
    d = d[(d["seconds_to_close"] <= seconds_before_close) & d["mid"].notna() & (d["best_ask"] > d["best_bid"])]
    s = d.sort_values("slot_ts").groupby("event_ticker", as_index=False).head(1)
    o = outcomes()
    s = s.merge(o.loc[o["usable"], ["event_ticker", "y"]], on="event_ticker")
    s["depth5"] = s["bids_vol_l5"] + s["asks_vol_l5"]
    # The four assets' windows share a close time and move together; resample them as one cluster.
    s["cluster"] = s["close_ts"].astype(str)
    return s.reset_index(drop=True)

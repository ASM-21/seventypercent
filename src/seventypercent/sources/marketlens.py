"""Polymarket order books with real bid and ask, from Marketlens's public sample.

2,278 binary markets in 7 events (one day of Bitcoin up-or-down markets, a full
MLB day, the World Cup final day, UFC 330, a Counter-Strike day, three days of
New York temperature buckets, a week of Apple price buckets), June to September
2026. ``snapshots.csv`` holds the best bid, best ask and depth of each market's
book every 5 minutes, from the first recorded book to settlement.

Each market's book is for its first listed outcome, so ``y`` is 1 when the
first outcome won. Track 9 checks that reading against the prices themselves.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache

import numpy as np
import pandas as pd

from ..registry import SOURCES, require

FOLDERS = tuple(sorted({p.split("/")[0] for p in SOURCES["marketlens"].files}))


def cluster_key(m: pd.DataFrame) -> pd.Series:
    """One real-world outcome path per cluster.

    A game's markets are listed under several event names ("Spain vs. Argentina",
    "... - More Markets", "... - Exact Score"), so the suffix after " - " is dropped.
    Bitcoin's 5-minute, 15-minute and hourly markets inside one hour all follow
    the same price path, so they share the hour in which they close.
    """
    game = m["event"].astype(str).str.split(" - ").str[0]
    hour = pd.to_datetime(m["close_time"], utc=True).dt.ceil("h").dt.strftime("%Y-%m-%dT%H")
    key = np.where(m["folder"].str.startswith("bitcoin"), hour, game)
    return m["folder"] + ":" + pd.Series(key, index=m.index)


@lru_cache(maxsize=1)
def markets() -> pd.DataFrame:
    parts = []
    for f in FOLDERS:
        d = pd.read_csv(require("marketlens", f"{f}/markets.csv"))
        d["folder"] = f
        parts.append(d)
    m = pd.concat(parts, ignore_index=True)
    for c in ("open_time", "close_time", "resolved_at", "data_start", "data_end"):
        m[c] = pd.to_datetime(m[c], utc=True)
    m["first_outcome"] = m["outcomes"].str.split("|").str[0]
    m["y"] = (m["winning_outcome"] == m["first_outcome"]).astype(int)
    m["cluster"] = cluster_key(m)
    return m


@lru_cache(maxsize=1)
def snapshots() -> pd.DataFrame:
    parts = [pd.read_csv(require("marketlens", f"{f}/snapshots.csv")) for f in FOLDERS]
    s = pd.concat(parts, ignore_index=True)
    s["time"] = pd.to_datetime(s["time"], utc=True)
    return s


def two_sided() -> pd.DataFrame:
    """Snapshots with a bid and an ask, taken before the market resolved, joined to the market."""
    m = markets()
    s = snapshots().merge(m[["market_id", "y", "resolved_at", "data_start", "folder", "cluster", "event"]],
                          on="market_id")
    s = s[s["best_bid"].notna() & s["best_ask"].notna() & (s["best_ask"] > s["best_bid"])
          & (s["time"] < s["resolved_at"])].copy()
    life = (s["resolved_at"] - s["data_start"]).dt.total_seconds()
    s["life_frac"] = np.where(life > 0, (s["time"] - s["data_start"]).dt.total_seconds() / life, np.nan)
    return s


def at_life_fraction(frac: float) -> pd.DataFrame:
    """Each market's first two-sided snapshot at or after ``frac`` of the way from first book to resolution."""
    s = two_sided()
    s = s[s["life_frac"] >= frac].sort_values("time")
    return s.groupby("market_id", as_index=False).head(1).reset_index(drop=True)


# Trade-level data. Each market's history file holds every order book snapshot,
# every change to a price level, and every trade, on one clock. Replaying it gives
# the best bid and ask standing just before each trade. ``side`` is the taker's
# side: BUY trades print at the ask, SELL trades at the bid (track 11 checks this).

TRADES_VERSION = 1


def replay(events: pd.DataFrame) -> pd.DataFrame:
    """Best bid and ask standing just before each trade in one market's history."""
    bids: dict[float, float] = {}
    asks: dict[float, float] = {}
    rows = []
    for row in events.itertuples(index=False):
        kind = row.event_type
        if kind == "snapshot":
            bids = {float(lv["price"]): float(lv["size"]) for lv in json.loads(row.bids)}
            asks = {float(lv["price"]): float(lv["size"]) for lv in json.loads(row.asks)}
        elif kind == "delta":
            book = bids if row.side == "BUY" else asks
            if row.size == 0:
                book.pop(row.price, None)
            else:
                book[row.price] = row.size
        elif kind == "trade":
            rows.append((row.t, row.price, row.size, row.side,
                         max(bids) if bids else np.nan, min(asks) if asks else np.nan))
    return pd.DataFrame(rows, columns=["t", "price", "size", "side", "bid", "ask"])


def _replay_file(args: tuple[str, str, int]) -> pd.DataFrame:
    market_id, path, resolved_ms = args
    t = replay(pd.read_parquet(require("marketlens_books", path)))
    t["market_id"] = market_id
    return t[t["t"] < resolved_ms]


@lru_cache(maxsize=1)
def trades() -> pd.DataFrame:
    """Every trade before resolution, with the book standing before it. Cached after the first build."""
    from concurrent.futures import ProcessPoolExecutor

    from ..registry import cache_dir

    commit = SOURCES["marketlens_books"].commit[:10]
    cache = cache_dir() / "marketlens_books" / f"derived-trades-{commit}-v{TRADES_VERSION}.parquet"
    if not cache.exists():
        m = markets()
        jobs = [(r.market_id, f"{r.folder}/{r.file}", int(r.resolved_at.value // 10**6)) for r in m.itertuples()]
        with ProcessPoolExecutor(max(1, (os.cpu_count() or 2))) as ex:
            parts = list(ex.map(_replay_file, jobs, chunksize=8))
        t = pd.concat(parts, ignore_index=True)
        cache.parent.mkdir(parents=True, exist_ok=True)
        t.to_parquet(cache.with_suffix(".part"))
        cache.with_suffix(".part").rename(cache)
    return pd.read_parquet(cache)

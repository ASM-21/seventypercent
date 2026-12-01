"""The 2026 World Cup priced on several venues at once (pm-watcher's public archive).

pm-watcher polled Polymarket, Kalshi, 42 and Predict.fun every 30 seconds during
the tournament and kept, for each of the 104 matches, every venue's last price
for home win, draw and away win before kickoff, plus the result. Venues report
different kinds of price: Polymarket's displayed outcome price, Kalshi's last
trade, 42's share of each outcome's market capitalisation (scores that fit no
outcome are dropped, so 42's three prices sum to well under 1), and
Predict.fun's displayed chance. Each venue's three prices are therefore
normalised to sum to 1 before scoring.

The archive records knockout results after extra time and penalties, so no
knockout match is level, while every venue priced the 90-minute result, in
which a draw is possible. Knockout matches cannot be scored against these
prices and are kept only to show the problem.

Prices come from each venue's public endpoints, so the file is fetched at run
time and never committed here.
"""

from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from ..registry import require

VENUES = ("polymarket", "kalshi", "42", "predict")
OUTCOMES = ("H", "D", "A")
RESULT = {"A": "H", "B": "A", "D": "D"}  # the archive codes the home side "A", the away side "B"


@lru_cache(maxsize=1)
def archive() -> dict:
    return json.loads(require("pmwatcher", "site/data/archive.json").read_text())


def games() -> pd.DataFrame:
    g = pd.DataFrame(archive()["games"])
    g["stage"] = np.where(g["grp"].str.len() == 1, "group", "knockout")
    g["level"] = g["sa"] == g["sb"]
    g["y"] = g["result"].map(RESULT)
    return g


def closing() -> pd.DataFrame:
    """One row per match and venue: raw and normalised home, draw and away prices."""
    rows = []
    for r in games().itertuples(index=False):
        for venue, o in (r.odds or {}).items():
            if venue in VENUES and o and len(o) == 3 and all(x is not None and x >= 0 for x in o):
                rows.append({"id": r.id, "stage": r.stage, "venue": venue, "y": r.y,
                             "H_raw": o[0] / 100, "D_raw": o[1] / 100, "A_raw": o[2] / 100})
    c = pd.DataFrame(rows)
    c["overround"] = c[["H_raw", "D_raw", "A_raw"]].sum(axis=1)
    c = c[c["overround"] > 0].copy()
    for k in OUTCOMES:
        c[k] = c[f"{k}_raw"] / c["overround"]
    return c.reset_index(drop=True)

"""Kalshi's election-day prices for the 2026 US midterms, next to the results.

475 House, Senate and governor races. Prices were read from Kalshi's public order
book on Nov 3, 2026 at 12:17 PM ET; settlements are Kalshi's own as of Nov 9,
2026. Races not yet settled are dropped.
"""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

from ..registry import require

PATH = "kalshi-midterms-2026.csv"


@lru_cache(maxsize=1)
def races() -> pd.DataFrame:
    d = pd.read_csv(require("midterms", PATH))
    d = d[d["winner"].isin(["D", "R"])].copy()
    # Normalise the two-sided quote to a probability that the Democrat wins.
    tot = d["democratic_price_pct"] + d["republican_price_pct"]
    d["p_dem"] = d["democratic_price_pct"] / tot
    d["overround"] = tot / 100 - 1
    d["y_dem"] = (d["winner"] == "D").astype(int)
    d["p_fav"] = d[["p_dem"]].assign(r=1 - d["p_dem"]).max(axis=1)
    d["fav_won"] = (d["favored"] == d["winner"]).astype(int)
    return d.reset_index(drop=True)

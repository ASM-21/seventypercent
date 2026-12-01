"""Polymarket and Manifold markets on the same question, hour by hour.

147 pairs of markets with identical resolution criteria, 2023 to 2025, hourly
closing prices on both venues and the shared outcome. Polymarket is traded for
real money; Manifold for play money. The upstream repository has no licence,
so this file is read from the local cache only and never committed.
"""

from __future__ import annotations

import zipfile
from functools import lru_cache

import pandas as pd

from ..registry import require

PATH = "polymarket_manifold_pairs.csv.zip"


@lru_cache(maxsize=1)
def hourly() -> pd.DataFrame:
    with zipfile.ZipFile(require("pairs", PATH)) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv") and not n.startswith("__MACOSX"))
        with z.open(name) as f:
            d = pd.read_csv(f)
    d = d.drop(columns=[c for c in d.columns if c.startswith("Unnamed") or c == ""], errors="ignore")
    d["hour"] = pd.to_datetime(d["hour"], format="ISO8601")
    d["expiry"] = pd.to_datetime(d["expiry"], format="ISO8601")
    d = d.sort_values(["pair_id", "hour"]).reset_index(drop=True)
    return d

"""Anthral Q-Dataset: resolved Kalshi, Polymarket and Metaculus markets.

The dataset's price column is ``twap``, a time-weighted average price over the
market's whole life. That is not a forecast at a fixed horizon: it averages
early prices with prices set after the answer was largely known. This module
therefore exposes it under ``kind = "twap"`` so no track can mistake it for a
point-in-time price, and the audit track checks whether it behaves like a
probability at all before anything else uses it.
"""

from __future__ import annotations

import json
from functools import lru_cache

import pandas as pd

from ..registry import require
from ..schema import PLATFORMS, frame

PATH = "dataset/questions/eval_set.json"


@lru_cache(maxsize=1)
def raw() -> pd.DataFrame:
    d = pd.DataFrame(json.loads(require("anthral", PATH).read_text()))
    d["y"] = (d["resolution"] == "yes").astype(int)
    d["t_resolved"] = pd.to_datetime(d["actual_resolve_time"].str[:10])
    d["t_created"] = pd.to_datetime(d["created_time"].str[:10], errors="coerce")
    return d


def observations(sources: tuple[str, ...] = ("kalshi", "metaculus")) -> pd.DataFrame:
    """Rows with a market-derived TWAP, in the shared schema.

    Polymarket is excluded by default because its TWAP fails the coherence check
    in the audit track (mutually exclusive outcomes sum to about 3).
    """
    d = raw()
    d = d[(d["twap_source"] == "market") & d["source"].isin(sources)]
    rows = pd.DataFrame(
        {
            "dataset": "anthral",
            "platform": d["source"],
            "market_id": d["id"],
            "event_id": d["event_id"],
            "t_obs": pd.NaT,
            "p": d["twap"].astype(float),
            "kind": "twap",
            "money": d["source"].map(lambda s: PLATFORMS[s][1]),
            "t_resolved": d["t_resolved"],
            "days_to_resolution": float("nan"),
            "y": d["y"],
            "provenance": "observed",
        }
    )
    out = frame(rows)
    out["volume"] = d["volume"].astype(float).values
    out["category"] = d["lossfunk_category"].values
    out["event_size"] = d["event_size"].values
    return out.reset_index(drop=True)

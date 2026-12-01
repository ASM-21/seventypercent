"""The shared observation table every track reads.

One row is one probability for one binary question at one moment, next to how
that question resolved. The columns are fixed so every track can be pointed at
any source.

Provenance is part of the schema. Every row says whether its probability was
``observed`` (read from a public record) or ``synthetic`` (made up for a test).
The loaders refuse synthetic rows unless a caller asks for them, and
``claims.py`` refuses synthetic results in FINDINGS.md.
"""

from __future__ import annotations

import pandas as pd

PLATFORMS = {
    # platform: (what the number is, what is at stake)
    "polymarket": ("price", "real"),
    "kalshi": ("price", "real"),
    "manifold": ("price", "play"),
    "metaculus": ("community", "none"),
    "infer": ("community", "none"),
    "superforecasters": ("forecast", "none"),
}

COLUMNS = {
    "dataset": "string",  # which registry source
    "platform": "string",  # key of PLATFORMS
    "market_id": "string",  # id on the platform
    "event_id": "string",  # group of related markets, or the market id when unknown
    "t_obs": "datetime64[ns]",  # when the probability was read
    "p": "float64",  # probability of YES
    "kind": "string",  # price, community, twap, forecast
    "money": "string",  # real, play, none
    "t_resolved": "datetime64[ns]",
    "days_to_resolution": "float64",
    "y": "int64",  # 1 if YES
    "provenance": "string",  # observed or synthetic
}

PROVENANCE = {"observed", "synthetic"}


class SchemaError(ValueError):
    pass


def frame(rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"missing columns: {missing}")
    df = df[list(COLUMNS)].copy()
    for c, t in COLUMNS.items():
        df[c] = df[c].astype(t)
    return df


def validate(df: pd.DataFrame, allow_synthetic: bool = False) -> pd.DataFrame:
    """Check the invariants every track relies on. Returns df unchanged."""
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"missing columns: {missing}")
    if df["p"].isna().any() or not df["p"].between(0, 1).all():
        raise SchemaError("p must be a probability in [0, 1]")
    if not df["y"].isin([0, 1]).all():
        raise SchemaError("y must be 0 or 1")
    bad = set(df["provenance"]) - PROVENANCE
    if bad:
        raise SchemaError(f"unknown provenance {bad}")
    if not allow_synthetic and (df["provenance"] == "synthetic").any():
        raise SchemaError("synthetic rows reached an analysis that only accepts observed data")
    unknown = set(df["platform"]) - set(PLATFORMS)
    if unknown:
        raise SchemaError(f"unknown platform {unknown}")
    if (df["days_to_resolution"].dropna() < 0).any():
        raise SchemaError("an observation is dated after its question resolved")
    return df

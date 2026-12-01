"""ForecastBench: market prices at fixed dates for questions that later resolved.

ForecastBench (Karger et al., 2025) samples questions from Polymarket, Manifold,
Metaculus and INFER every two weeks. Each question set records the market value
at a *freeze date*. Each resolution set records, for every question, either the
final outcome (``resolved: true``) or the market value at a later horizon date
(``resolved: false``). Read together, they give each resolved market a short
price path: every freeze value and every horizon value dated before it resolved.

Only binary questions with a single string id are used. ForecastBench's
combination questions (two questions joined by a logical operator) are dropped,
because their probability is not a market price.
"""

from __future__ import annotations

import json
from functools import lru_cache

import pandas as pd

from ..registry import SOURCES, require
from ..schema import PLATFORMS, frame

MARKET_SOURCES = ("polymarket", "manifold", "metaculus", "infer")


def _files(kind: str) -> list[str]:
    return sorted(p for p in SOURCES["forecastbench"].files if p.startswith(f"datasets/{kind}/"))


@lru_cache(maxsize=1)
def questions() -> pd.DataFrame:
    """Every (question set, market question) pair with its freeze value."""
    rows = []
    for path in _files("question_sets"):
        d = json.loads(require("forecastbench", path).read_text())
        for q in d["questions"]:
            if q["source"] not in MARKET_SOURCES or not isinstance(q["id"], str):
                continue
            try:
                v = float(q["freeze_datetime_value"])
            except (TypeError, ValueError):
                continue
            rows.append(
                {
                    "question_set": path.rsplit("/", 1)[-1],
                    "platform": q["source"],
                    "market_id": q["id"],
                    "question": q["question"],
                    "freeze": pd.Timestamp(q["freeze_datetime"][:10]),
                    "value": v,
                    "close": q.get("market_info_close_datetime", "N/A"),
                    "url": q.get("url", ""),
                }
            )
    df = pd.DataFrame(rows)
    df["close"] = pd.to_datetime(df["close"].where(df["close"] != "N/A").str[:10], errors="coerce")
    return df


@lru_cache(maxsize=1)
def resolutions() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(outcomes, horizon values). Outcomes: one row per resolved market."""
    outcome, path_rows = {}, []
    for path in _files("resolution_sets"):
        d = json.loads(require("forecastbench", path).read_text())
        due = pd.Timestamp(d["forecast_due_date"])
        for r in d["resolutions"]:
            if r["source"] not in MARKET_SOURCES or not isinstance(r["id"], str):
                continue
            key = (r["source"], r["id"])
            if r["resolved"]:
                outcome.setdefault(key, (pd.Timestamp(r["resolution_date"]), float(r["resolved_to"]), due))
            else:
                path_rows.append(
                    {
                        "platform": r["source"],
                        "market_id": r["id"],
                        "t": pd.Timestamp(r["resolution_date"]),
                        "value": float(r["resolved_to"]),
                    }
                )
    out = pd.DataFrame(
        [{"platform": k[0], "market_id": k[1], "t_resolved": v[0], "y": v[1], "first_seen_resolved": v[2]}
         for k, v in outcome.items()]
    )
    return out, pd.DataFrame(path_rows)


def check_outcomes_consistent() -> int:
    """Number of markets whose recorded outcome differs between resolution sets (should be 0)."""
    seen: dict[tuple[str, str], set[float]] = {}
    for path in _files("resolution_sets"):
        d = json.loads(require("forecastbench", path).read_text())
        for r in d["resolutions"]:
            if r["source"] in MARKET_SOURCES and isinstance(r["id"], str) and r["resolved"]:
                seen.setdefault((r["source"], r["id"]), set()).add(float(r["resolved_to"]))
    return sum(len(v) > 1 for v in seen.values())


@lru_cache(maxsize=1)
def observations() -> pd.DataFrame:
    """Every dated probability for every resolved market, in the shared schema."""
    q = questions()
    out, horizon = resolutions()
    freeze = q.rename(columns={"freeze": "t"})[["platform", "market_id", "t", "value"]]
    allobs = pd.concat([freeze, horizon], ignore_index=True).drop_duplicates()
    m = allobs.merge(out, on=["platform", "market_id"], how="inner")
    m = m[m["t"] < m["t_resolved"]]
    m = m[m["y"].isin([0.0, 1.0])]
    rows = pd.DataFrame(
        {
            "dataset": "forecastbench",
            "platform": m["platform"],
            "market_id": m["market_id"],
            "event_id": m["market_id"],
            "t_obs": m["t"],
            "p": m["value"].clip(0, 1),
            "kind": m["platform"].map(lambda s: PLATFORMS[s][0]),
            "money": m["platform"].map(lambda s: PLATFORMS[s][1]),
            "t_resolved": m["t_resolved"],
            "days_to_resolution": (m["t_resolved"] - m["t"]).dt.days.astype(float),
            "y": m["y"].astype(int),
            "provenance": "observed",
        }
    )
    return frame(rows).sort_values(["platform", "market_id", "t_obs"]).reset_index(drop=True)


def first_observation(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per market: its earliest dated probability. The unit for calibration."""
    obs = observations() if obs is None else obs
    return obs.sort_values("t_obs").groupby(["platform", "market_id"], as_index=False).head(1).reset_index(drop=True)


def superforecasters() -> pd.DataFrame:
    """Superforecaster forecasts on the 2024-07-21 round, market questions only."""
    path = "datasets/forecast_sets/2024-07-21/2024-07-21.ForecastBench.human_super_individual.json"
    d = json.loads(require("forecastbench", path).read_text())
    rows = [
        {"platform": f["source"], "market_id": f["id"], "forecast": float(f["forecast"]), "user_id": f["user_id"]}
        for f in d["forecasts"]
        if f["source"] in MARKET_SOURCES and isinstance(f["id"], str)
    ]
    return pd.DataFrame(rows)

"""Scoring and resampling used by every track. Plain numpy, no model libraries.

Conventions
-----------
* Brier score: mean squared error of the probability against the 0/1 outcome.
* Calibration slope: ``b`` in ``logit P(y=1) = a + b * logit(p)``, fit by
  maximum likelihood. ``b = 1`` and ``a = 0`` mean the prices are calibrated.
  ``b > 1`` means prices are too timid: longshots win less often and favourites
  more often than priced. That is the favourite-longshot bias. ``b < 1`` means
  prices are too extreme (overconfident).
* Probabilities are clipped to [CLIP, 1 - CLIP] before taking logits, because a
  price of exactly 0 or 1 has no logit. CLIP is an analyst choice and the
  falsification track varies it.
* Resampling is always by cluster (market, event or pair), never by row, so
  repeated observations of one market do not count as independent evidence.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

CLIP = 0.01
BINS = (0.0, 0.05, 0.15, 0.30, 0.50, 0.70, 0.85, 0.95, 1.0)


def logit(p: np.ndarray, clip: float = CLIP) -> np.ndarray:
    p = np.clip(np.asarray(p, float), clip, 1 - clip)
    return np.log(p / (1 - p))


def brier(p, y) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def log_loss(p, y, clip: float = CLIP) -> float:
    p = np.clip(np.asarray(p, float), clip, 1 - clip)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def reliability(p, y, bins=BINS) -> pd.DataFrame:
    """Per-bin count, mean price and observed frequency, with a Wilson 95% interval."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.asarray(bins, float)
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    rows = []
    for i in range(len(edges) - 1):
        m = idx == i
        n = int(m.sum())
        if n == 0:
            continue
        k = y[m].sum()
        f = k / n
        z = 1.96
        den = 1 + z * z / n
        c = (f + z * z / (2 * n)) / den
        h = z * np.sqrt(f * (1 - f) / n + z * z / (4 * n * n)) / den
        rows.append(
            {"lo": edges[i], "hi": edges[i + 1], "n": n, "price": float(p[m].mean()), "freq": float(f),
             "freq_lo": float(c - h), "freq_hi": float(c + h)}
        )
    return pd.DataFrame(rows)


def ece(p, y, bins=BINS) -> float:
    """Expected calibration error: count-weighted mean |price - frequency| over bins."""
    r = reliability(p, y, bins)
    return float((r["n"] * (r["price"] - r["freq"]).abs()).sum() / r["n"].sum())


def murphy(p, y, bins=BINS) -> dict:
    """Binned Murphy decomposition: Brier ~ reliability - resolution + uncertainty."""
    r = reliability(p, y, bins)
    ybar = float(np.mean(y))
    n = r["n"].sum()
    rel = float((r["n"] * (r["price"] - r["freq"]) ** 2).sum() / n)
    res = float((r["n"] * (r["freq"] - ybar) ** 2).sum() / n)
    unc = ybar * (1 - ybar)
    return {"reliability": rel, "resolution": res, "uncertainty": unc, "brier": brier(p, y)}


@dataclass
class Recal:
    a: float
    b: float
    n: int
    converged: bool


def recalibration(p, y, clip: float = CLIP, iters: int = 50) -> Recal:
    """Fit logit P(y) = a + b logit(p) by Newton-Raphson (logistic regression)."""
    x = logit(p, clip)
    y = np.asarray(y, float)
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([0.0, 1.0])
    ok = False
    for _ in range(iters):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        w = np.clip(mu * (1 - mu), 1e-9, None)
        H = X.T @ (X * w[:, None]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (y - mu))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            ok = True
            break
    return Recal(float(beta[0]), float(beta[1]), len(y), ok)


def cluster_bootstrap(df: pd.DataFrame, cluster: str, stat, n_boot: int = 2000, seed: int = 0) -> np.ndarray:
    """Resample whole clusters with replacement and recompute ``stat(df)``."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby(cluster, sort=False)]
    k = len(groups)
    out = np.empty(n_boot)
    for i in range(n_boot):
        pick = rng.integers(0, k, k)
        out[i] = stat(pd.concat([groups[j] for j in pick], ignore_index=True))
    return out


def fast_index_bootstrap(n_clusters: int, n_boot: int = 2000, seed: int = 0) -> np.ndarray:
    """Cluster index draws, for stats that can be computed from per-cluster arrays."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, n_clusters, (n_boot, n_clusters))


def ci(samples: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    a = (1 - level) / 2
    return float(np.nanpercentile(samples, 100 * a)), float(np.nanpercentile(samples, 100 * (1 - a)))


def poisson_binomial(probs) -> np.ndarray:
    """P(K = k) for k = 0..n, K a sum of independent Bernoullis with these probabilities."""
    dist = np.zeros(len(probs) + 1)
    dist[0] = 1.0
    for q in probs:
        dist[1:] = dist[1:] * (1 - q) + dist[:-1] * q
        dist[0] *= 1 - q
    return dist

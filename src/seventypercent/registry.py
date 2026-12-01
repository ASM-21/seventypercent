"""Commit-pinned public data sources.

Every file is downloaded from a fixed upstream commit and checked against a
sha256. A changed upstream file fails the fetch instead of silently changing a
result. Nothing here needs an account, an API key or a trading login.

The live market APIs (Polymarket, Manifold, Kalshi, Metaculus, PredictIt) were
unreachable from the build environment, so every source is a public GitHub
mirror maintained by someone else. Each mirror's licence is recorded here and in
NOTICE. Sources without a licence are fetched at run time and never committed.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"


@dataclass(frozen=True)
class Source:
    key: str
    repo: str
    commit: str
    licence: str
    redistributable: bool
    files: dict[str, str]  # path -> sha256
    citation: str
    note: str = ""

    def url(self, path: str) -> str:
        return RAW.format(repo=self.repo, commit=self.commit, path=path)


_FB_PINS = json.loads((Path(__file__).parent / "forecastbench_pins.json").read_text())

SOURCES: dict[str, Source] = {
    "forecastbench": Source(
        key="forecastbench",
        repo="forecastingresearch/forecastbench-datasets",
        commit="58fc550debdd3870b0d0813fcefa7b8d650972fe",
        licence="CC BY-SA 4.0",
        redistributable=True,
        files=_FB_PINS,
        citation=(
            "Karger, Bastani, Chen, Jacobs, Halawi, Zhang and Tetlock (2025). "
            "ForecastBench: A Dynamic Benchmark of AI Forecasting Capabilities. ICLR 2025."
        ),
        note="Question sets carry a market price at a freeze date; resolution sets carry the outcome "
        "or the market value at later horizon dates. Superforecaster forecasts for the 2024-07-21 round.",
    ),
    "anthral": Source(
        key="anthral",
        repo="Anthral-Labs/anthral-q-dataset",
        commit="5730c5ac080f98eaa190d32781cd9c80fd4aa3fd",
        licence="MIT",
        redistributable=True,
        files={
            "dataset/questions/eval_set.json": "9facda0bf7476b60c9e5641aabbce4e08205ff6616bfe322c8ee6ff45982924f",
        },
        citation="Anthral Labs (2026). Anthral Q-Dataset v1.0: leakage-proof prediction-market evaluation set.",
        note="10,206 resolved Kalshi, Polymarket and Metaculus markets with a lifetime time-weighted price.",
    ),
    "pairs": Source(
        key="pairs",
        repo="wrongshot/manifold-polymarket-pairs",
        commit="326f9c9eda9439be627a95b48e2f0835aa1d9d2e",
        licence="none stated",
        redistributable=False,
        files={
            "polymarket_manifold_pairs.csv.zip": "6d0e07c3a58680aab57ce9c0b535f08a0cc5c65b249a521e6fd2ddaacb7b5496",
        },
        citation="wrongshot (2025). Polymarket-Manifold paired data: 147 market pairs with identical resolution criteria.",
        note="No licence file upstream. Downloaded at run time for analysis; never committed here.",
    ),
    "midterms": Source(
        key="midterms",
        repo="Div770770/kalshi-midterms-2026",
        commit="3000f05892b211ff4007b3e07dae721ffeaa56cc",
        licence="CC BY 4.0",
        redistributable=True,
        files={
            "kalshi-midterms-2026.csv": "2700285eb27475510c4cf2af850e903cfcdee840bf135b9a0da9e77b0b0c02fd",
        },
        citation="Div770770 (2026). Kalshi 2026 midterm prices against the results.",
        note="Kalshi election-day prices (Nov 3, 2026, 12:17 PM ET) and Kalshi settlements as of Nov 9, 2026.",
    ),
}


def cache_dir() -> Path:
    root = Path(os.environ.get("SEVENTYPERCENT_CACHE", Path.home() / ".cache" / "seventypercent"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def local_path(source: str, path: str) -> Path:
    return cache_dir() / source / path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PinError(RuntimeError):
    pass


def fetch(source: str, verbose: bool = True) -> list[Path]:
    """Download every pinned file of one source, verifying its sha256."""
    src = SOURCES[source]
    out = []
    for path, digest in sorted(src.files.items()):
        dest = local_path(source, path)
        if dest.exists() and sha256(dest) == digest:
            out.append(dest)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        if verbose:
            print(f"  {source}: {path}")
        with urllib.request.urlopen(src.url(path), timeout=120) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        got = sha256(tmp)
        if got != digest:
            tmp.unlink()
            raise PinError(f"{source}/{path}: sha256 {got} does not match the pin {digest}")
        tmp.replace(dest)
        out.append(dest)
    return out


def fetch_all(verbose: bool = True) -> None:
    for key in SOURCES:
        if verbose:
            print(f"{key} @ {SOURCES[key].commit[:10]} ({SOURCES[key].licence})")
        fetch(key, verbose=verbose)


def require(source: str, path: str) -> Path:
    """Path to a fetched file, or a clear error telling the user to fetch."""
    p = local_path(source, path)
    if not p.exists():
        raise FileNotFoundError(f"{source}/{path} is not downloaded. Run `seventypercent fetch` first.")
    return p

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
    url_template: str = ""  # set for files served from a tagged release instead of the git tree

    def url(self, path: str) -> str:
        if self.url_template:
            return self.url_template.format(repo=self.repo, commit=self.commit, path=path)
        return RAW.format(repo=self.repo, commit=self.commit, path=path)


_FB_PINS = json.loads((Path(__file__).parent / "forecastbench_pins.json").read_text())
_ML_PINS = json.loads((Path(__file__).parent / "marketlens_pins.json").read_text())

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
    "marketlens": Source(
        key="marketlens",
        repo="marketlenstrade/polymarket-historical-data",
        commit="6eb9b8efda545eddafb2a8f75acb4bcbca6db019",
        licence="CC BY 4.0",
        redistributable=True,
        files={
            "apple-weekly-2026-06-12/markets.csv": "fba4ff116d6345d2902355c80d1f253d17ecd1a80f8d9aa3fc27e25381556cf0",
            "apple-weekly-2026-06-12/snapshots.csv": "b2103fa0d0da5308cd64b66d351d2031a78e7f546394762bea012551c29bb3be",
            "bitcoin-5m-15m-hourly-2026-06-15/markets.csv": "7b359c34f3030b42f6a39ea0c62a4027dcf7bf8d9d01f7c2f749fcf76b499556",
            "bitcoin-5m-15m-hourly-2026-06-15/snapshots.csv": "f6429dabdfb88e802e95d9488840887de33c5dc2a60792d1c77c5f0e744f8af5",
            "counter-strike-2026-09-10/markets.csv": "85152cf95d427575f9c7658a41b9235e8027467817125bc02ae92bbe813e2274",
            "counter-strike-2026-09-10/snapshots.csv": "ab74b032f82283d0ac48c15a66040ba42a681931db80704767b17d43c0906e5c",
            "mlb-2026-07-05/markets.csv": "50315b843d8fcf70026eab86a3283e40a40519f17ef26ccbabb1a3b7d0cf8b4b",
            "mlb-2026-07-05/snapshots.csv": "99dfb5e0fd0e6ac2e5da214e427040d16aeb0650ca8dc76ecab19adefe24aacd",
            "nyc-weather-2026-07-16/markets.csv": "df3b86dc3041e572446635068a0885b2adce683f1477313b585a5f0b303423df",
            "nyc-weather-2026-07-16/snapshots.csv": "b8bb7690a01a0b569f5a81a729cf14cfa71a9d06453c3010065a5b784ccd7423",
            "ufc-330-2026-08-16/markets.csv": "19ea1b738fe9427aa8ef68ced85b82dcbde6a6c382e7f883bf3b64d096d70384",
            "ufc-330-2026-08-16/snapshots.csv": "526195d9bf5ed6f7e6b94bc98d69227fb5f4c4bef2e201ac5f7dada618bb97bb",
            "world-cup-final-2026-07-19/markets.csv": "280907d6d9c24d39d0dc1d08ad0b28ecb6a50af0dc089b3f2a17e6c6e65c92a6",
            "world-cup-final-2026-07-19/snapshots.csv": "a4106afbe1835e0d865661361d11c91ac26f0831d637330514d0358ade39ec29",
        },
        citation="Marketlens (2026). Polymarket historical data, https://marketlens.trade.",
        note="Polymarket order book summaries every 5 minutes for 2,278 markets in 7 events, June to September 2026.",
    ),
    "kalshi_crypto": Source(
        key="kalshi_crypto",
        repo="prieslei/kalshi-crypto-orderbook-dataset",
        commit="v1.0",
        licence="MIT for the documentation; the data is derived from Kalshi's public endpoints under Kalshi's terms",
        redistributable=False,
        url_template="https://github.com/{repo}/releases/download/{commit}/{path}",
        files={
            "kl_2026-10-09.parquet": "b21b2a5df03310355a82f6376c63faafaacb6f8556693809638041d65403d72c",
            "kl_2026-10-10.parquet": "f8d31b72aaf39c23444dddf4259df5cb12aefb6aefcdc7237d232dda033ec19f",
            "kl_2026-10-11.parquet": "64bd4c765f717090fc551f8e0083b1559a29a6cfee7d6c3f4f10dfc7967dd1d4",
            "kl_2026-10-12.parquet": "cfd6f44aaf75d1b21613d3e99819031c3c862ad788d08dd399d97fa1ec0c284d",
            "kl_2026-10-13.parquet": "40d1b4e5171e05f053943f4bd6db08ba3463dc5be0436a7f79a7443678ac651f",
            "kl_2026-10-14.parquet": "56646c9925af2899b492115055408124a334d4b09f3080a6dadc91156dce9140",
            "kl_2026-10-15.parquet": "1e2825f6f025ec13fd848283656d599cf36251e0775516525f0100b54792ce2b",
            "kl_2026-10-16.parquet": "24cfb32ae2f1585723685b47c3dd445b0f944848834eeee18ecf7efd0a04c73a",
            "kl_2026-10-17.parquet": "4b2c41301e08db60ae17d1cbd690b05201c72d7812c2c05fe95a37f57f71dcdb",
            "kl_2026-10-18.parquet": "0d2e7f46755ec6efbb17a9bb54962abcd8e746172931403b9a403336942d5117",
            "kl_2026-10-19.parquet": "e65f016541665f9160530c28dedd740ed8ff892ef8f9754d668d31df1851a0ae",
            "kl_2026-10-20.parquet": "98dcd6c646cc8859ac0f127118cb298d4b92a3585e3de56180e82d1946648c38",
            "kl_2026-10-21.parquet": "be48e443cbd98e13740bda2aa7942ba72611ad66b8cebffa13c9e957bce67e10",
            "kl_2026-10-22.parquet": "42f6b7606010b4fd6a759738bc87581df7ed0f0a940df58ec95edda80ca8eb1c",
            "kl_2026-10-23.parquet": "ab1f31062819bc92472af4c293ed1c8f4169b407d00e4391ea84f3d8235e3b10",
        },
        citation="Prieslei (2026). Kalshi 15-minute crypto markets, order book dataset, release v1.0.",
        note="Kalshi BTC, ETH, SOL and XRP 15-minute markets, order book every 5 seconds, Oct 9 to 23, 2026 (UTC): "
        "all 15 days, from the release assets. The three days also committed upstream (Oct 21 to 23, at commit "
        "2fd65eb0a9) are byte-identical to the release copies.",
    ),
    "pmwatcher": Source(
        key="pmwatcher",
        repo="yixuuuan/pm-watcher",
        commit="16a9161f7cad670de7270f2c429a3b9e16a19ded",
        licence="MIT for the code; the prices come from each venue's public endpoints under that venue's terms",
        redistributable=False,
        files={"site/data/archive.json": "c04b6025a625ff7b7ae855672c785e1bd20504e48e7b634e584056ec061a730f"},
        citation="Yixuan (2026). pm-watcher: World Cup cross-platform pricing monitor, archive release 1.0.0.",
        note="The 2026 World Cup's 104 matches priced on Polymarket, Kalshi, 42, Predict.fun (and Manifold for "
        "the title), polled every 30 seconds, with each venue's closing 1X2 price and the result.",
    ),
    "marketlens_books": Source(
        key="marketlens_books",
        repo="marketlenstrade/polymarket-historical-data",
        commit="6eb9b8efda545eddafb2a8f75acb4bcbca6db019",
        licence="CC BY 4.0",
        redistributable=True,
        files=_ML_PINS,
        citation="Marketlens (2026). Polymarket historical data, https://marketlens.trade.",
        note="Every order book change and trade for the same 2,278 markets (about 230 MB of Parquet).",
    ),
    "predictit2018": Source(
        key="predictit2018",
        repo="k5cents/predelect",
        commit="cc973d5878daeeedd4f6e3b15912f11277817252",
        licence="none stated",
        redistributable=False,
        files={
            "2018/data/DailyMarketData.zip": "f6737df5f45840b4235ee8b03c0e542cf24ca3fbf937d3a6e6763a2da057ac21",
        },
        citation="Nicholls, K. (2018). predelect: PredictIt electoral market data, 2018 daily prices.",
        note="Daily open, high, low and close for PredictIt's 118 race markets of the 2018 midterms, Jan 2017 to "
        "Dec 2018. No licence file upstream. Downloaded at run time for analysis; never committed here.",
    ),
    "predictit2016": Source(
        key="predictit2016",
        repo="k5cents/predelect",
        commit="cc973d5878daeeedd4f6e3b15912f11277817252",
        licence="none stated",
        redistributable=False,
        files={
            "2016/data/DailyMarketData.zip": "45e8a7d3ca39be07d3fbb432cd43b1c17bf4996291effa63a6ed7fdfe34e4c19",
        },
        citation="Nicholls, K. (2018). predelect: PredictIt electoral market data, 2016 daily prices.",
        note="Daily open, high, low and close for PredictIt's 33 congressional markets of the 2016 cycle. No "
        "licence file upstream. Downloaded at run time for analysis; never committed here.",
    ),
    "medsl": Source(
        key="medsl",
        repo="MEDSL/constituency-returns",
        commit="fe67c056502fc09ddb1ace2ff8f87c53233a744e",
        licence="none stated; compiled from the Clerk of the House's official returns",
        redistributable=False,
        files={
            "1976-2018-house.csv": "e7fc0f913c16d1f143f4b425f4722de2fb5f1d8781d2391096d76c9651a6ce2a",
            "1976-2018-senate.csv": "8ab824d9acca70ad54dc69f9b191c5cea604cd5bbda2f8777e968cf25bada50e",
        },
        citation="MIT Election Data and Science Lab. Constituency-level election returns, 1976-2018.",
        note="District-level House and state-level Senate returns. Used for the 2016 outcomes and to check "
        "FiveThirtyEight's 2018 outcomes. Downloaded at run time; never committed here.",
    ),
    "fte2018": Source(
        key="fte2018",
        repo="fivethirtyeight/data",
        commit="4c1ff5e3aef1816ae04af63218015066e186c147",
        licence="CC BY 4.0",
        redistributable=True,
        files={
            "forecast-review/forecast_results_2018.csv": "f06b04061ecf9af5996c433b9b9de3be2045ef615e53bfdf794ebae587e136a8",
        },
        citation="FiveThirtyEight (2018). How FiveThirtyEight's 2018 midterm forecasts did: forecast_results_2018.csv.",
        note="FiveThirtyEight's final classic, deluxe and lite forecasts for every 2018 House, Senate and governor "
        "race (morning of Nov 6, 2018), with the winner as of Dec 3, 2018.",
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


def _fetch_one(src: Source, path: str, digest: str, verbose: bool) -> Path:
    dest = local_path(src.key, path)
    if dest.exists() and sha256(dest) == digest:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    if verbose:
        print(f"  {src.key}: {path}")
    with urllib.request.urlopen(src.url(path), timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    got = sha256(tmp)
    if got != digest:
        tmp.unlink()
        raise PinError(f"{src.key}/{path}: sha256 {got} does not match the pin {digest}")
    tmp.replace(dest)
    return dest


def fetch(source: str, verbose: bool = True, workers: int = 16) -> list[Path]:
    """Download every pinned file of one source, verifying its sha256. Files download in parallel."""
    from concurrent.futures import ThreadPoolExecutor

    src = SOURCES[source]
    items = sorted(src.files.items())
    if len(items) > 50 and verbose:
        print(f"  {source}: {len(items):,} files")
        verbose = False
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda kv: _fetch_one(src, kv[0], kv[1], verbose), items))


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

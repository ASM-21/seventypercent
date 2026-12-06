"""The 2018 US midterms: PredictIt's eve-of-election prices next to FiveThirtyEight's forecasts and the results.

PredictIt listed 118 markets on 2018 House and Senate races (Kiernan Nicholls's
public archive of its daily prices). Two kinds of market exist: "which party will
win" with a Democratic and a Republican contract, and "will incumbent X be
re-elected" with one contract. Each is mapped by hand to FiveThirtyEight's race
code. The price is the close on Monday, November 5, 2018, the last full trading
day before polls opened. A party market's two closes are normalised to sum to
one; an incumbent market's close is the incumbent party's probability.

Dropped, by rule and before scoring:

* incumbent markets on someone who was not on the November ballot (Ryan, Flake,
  Issa, Shea-Porter retired) and Feinstein's, a Democrat-against-Democrat race
  that a party probability cannot describe;
* an incumbent market when a party market covers the same race (the party
  market is kept);
* races FiveThirtyEight lists as uncalled on December 3, 2018 (CA-21, NC-9).

PA-15's market opened before Pennsylvania's 2018 redistricting; its price on
the eve (4% Democratic) shows it was trading the new, safely Republican PA-15,
so it is kept. Daily closes are last trades, and a thin market's last trade can
be one odd print (NJ-2 closed at 44 cents Democratic on November 5 after weeks
at 96 to 98), so the track also reports every figure at the November 4 close.

Outcomes are FiveThirtyEight's ``Democrat_Won``, which counts independents who
caucus with the Democrats (Sanders, King) as Democratic, as their forecasts do.
"""

from __future__ import annotations

import zipfile
from functools import lru_cache

import pandas as pd

from ..registry import require

PI_PATH = "2018/data/DailyMarketData.zip"
FTE_PATH = "forecast-review/forecast_results_2018.csv"
PRICE_DATE = pd.Timestamp("2018-11-05")

NOT_ON_BALLOT = {3455: "Ryan retired", 3507: "Flake retired", 3521: "Issa retired", 3539: "Shea-Porter retired",
                 3857: "Feinstein faced another Democrat"}

# Incumbent markets: market id -> (FiveThirtyEight race, incumbent's party).
INCUMBENT = {
    2918: ("MA-S1", "D"), 2928: ("TX-S1", "R"), 2940: ("VT-S1", "D"), 2941: ("WV-S1", "D"),
    2998: ("IN-S1", "D"), 2999: ("FL-S1", "D"), 3450: ("CA-12", "D"), 3480: ("ND-S1", "D"),
    3481: ("MT-S1", "D"), 3484: ("MO-S1", "D"), 3485: ("WI-S1", "D"), 3489: ("MI-S1", "D"),
    3490: ("OH-S1", "D"), 3496: ("NJ-S1", "D"), 3497: ("NM-S1", "D"), 3503: ("ME-S1", "D"),
    3513: ("TX-23", "R"), 3514: ("NE-2", "R"), 3520: ("CA-25", "R"), 3522: ("CA-10", "R"),
    3530: ("CO-6", "R"), 3531: ("FL-26", "R"), 3532: ("MN-2", "R"), 3538: ("VA-10", "R"),
    3608: ("NV-S1", "R"), 3905: ("CA-22", "R"), 4231: ("NE-S1", "R"), 4232: ("PA-S1", "D"),
    4341: ("CO-5", "R"), 4775: ("CA-21", "R"), 4776: ("CA-45", "R"), 4779: ("IL-6", "R"),
    4780: ("IL-13", "R"), 4784: ("NJ-3", "R"), 4787: ("OH-1", "R"), 4790: ("TX-7", "R"),
    4791: ("TX-32", "R"), 4795: ("CA-50", "R"), 4798: ("VA-7", "R"), 4799: ("PA-1", "R"),
    4807: ("IA-1", "R"),
}
# Party markets whose symbol does not spell the race.
SPECIAL_SYMBOLS = {"PARTY.MNSEN.18": "MN-S2", "SPEC.MSSEN.18": "MS-S2", "TNSEN18": "TN-S1", "AZSEN18": "AZ-S1",
                   "PASEN18": "PA-S1", "VASEN18": "VA-S1", "AKAL.2018": "AK-1", "MTAL.2018": "MT-1",
                   "OH12G.2018": "OH-12"}


def _race_from_symbol(sym: str) -> str:
    if sym in SPECIAL_SYMBOLS:
        return SPECIAL_SYMBOLS[sym]
    code = sym.split(".")[0]
    return f"{code[:2]}-{int(code[2:])}"


@lru_cache(maxsize=1)
def daily() -> pd.DataFrame:
    with zipfile.ZipFile(require("predictit2018", PI_PATH)) as z:
        with z.open("DailyMarketData.csv") as f:
            d = pd.read_csv(f, sep="|", encoding="utf-16")
    d.columns = [c.strip() for c in d.columns]
    d["Date"] = pd.to_datetime(d["Date"])
    return d


@lru_cache(maxsize=1)
def fivethirtyeight() -> pd.DataFrame:
    """One row per race: the three model versions' Democratic probability and the outcome."""
    f = pd.read_csv(require("fte2018", FTE_PATH))
    w = f.pivot_table(index=["race", "branch"], columns="version", values="Democrat_WinProbability").reset_index()
    w.columns = ["race", "branch", *[f"p538_{c}" for c in w.columns[2:]]]
    o = f[f["version"] == "classic"][["race", "Democrat_Won", "Republican_Won", "uncalled"]]
    w = w.merge(o, on="race")
    w["y_dem"] = w["Democrat_Won"].astype(int)
    return w.reset_index(drop=True)


@lru_cache(maxsize=4)
def markets(price_date: pd.Timestamp = PRICE_DATE) -> pd.DataFrame:
    """Every PredictIt market with its race, its eve-of-election Democratic probability and why it is kept or not."""
    d = daily()
    eve = d[d["Date"] == price_date]
    rows = []
    for (mid, sym), g in eve.groupby(["MarketId", "MarketSymbol"]):
        mid = int(mid)
        if mid in NOT_ON_BALLOT:
            race, kind, p_dem, over = "", "incumbent", float(g["ClosePrice"].iloc[0]), float("nan")
        elif mid in INCUMBENT:
            race, party = INCUMBENT[mid]
            p_inc = float(g["ClosePrice"].iloc[0])
            p_dem, kind, over = (p_inc if party == "D" else 1 - p_inc), "incumbent", float("nan")
        else:
            race, kind = _race_from_symbol(sym), "party"
            c = g.set_index(g["ContractName"].str.split().str[0])["ClosePrice"]
            p_dem, over = float(c["Democratic"] / (c["Democratic"] + c["Republican"])), float(c.sum() - 1)
        rows.append({"market_id": mid, "symbol": sym, "race": race, "kind": kind, "p_dem": p_dem, "overround": over})
    m = pd.DataFrame(rows)
    m["drop"] = ""
    m.loc[m["market_id"].isin(NOT_ON_BALLOT), "drop"] = "not a two-party race on the ballot"
    dup = m[m["drop"] == ""].groupby("race")["kind"].transform(lambda k: (k == "party").any() & (k == "incumbent"))
    m.loc[dup[dup].index, "drop"] = "same race as a party market"
    fte = fivethirtyeight()
    m = m.merge(fte, on="race", how="left")
    m.loc[(m["drop"] == "") & (m["uncalled"] == 1), "drop"] = "uncalled on Dec 3, 2018"
    return m


@lru_cache(maxsize=4)
def races(price_date: pd.Timestamp = PRICE_DATE) -> pd.DataFrame:
    """The scored races: one per race, with the market's and FiveThirtyEight's Democratic probability."""
    m = markets(price_date)
    r = m[m["drop"] == ""].copy()
    r["p_fav"] = r["p_dem"].where(r["p_dem"] >= 0.5, 1 - r["p_dem"])
    r["favored"] = r["p_dem"].ge(0.5).map({True: "D", False: "R"})
    r["fav_won"] = ((r["favored"] == "D") == (r["y_dem"] == 1)).astype(int)
    return r.reset_index(drop=True)
